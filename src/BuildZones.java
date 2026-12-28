import de.topobyte.osm4j.core.model.iface.*;
import de.topobyte.osm4j.core.model.util.OsmModelUtil;
import de.topobyte.osm4j.pbf.seq.PbfIterator;
import org.geotools.api.feature.simple.SimpleFeature;
import org.geotools.api.referencing.crs.CoordinateReferenceSystem;
import org.geotools.api.referencing.operation.MathTransform;
import org.geotools.geometry.jts.JTS;
import org.geotools.referencing.CRS;
import org.geotools.referencing.crs.DefaultGeographicCRS;
import org.locationtech.jts.geom.*;
import org.locationtech.jts.geom.prep.PreparedGeometry;
import org.locationtech.jts.geom.prep.PreparedGeometryFactory;
import org.locationtech.jts.index.strtree.STRtree;
import org.matsim.core.utils.gis.GeoFileReader;

import java.io.*;
import java.nio.file.*;
import java.util.*;

/**
 * Dhaka city thana zones with OSM indicators.
 *
 * Usage (from the repository root):
 *   java -Xmx12g -cp <matsim jar> src/BuildZones.java "raw/boundaries/hdx_admin/Upazila Shape File 553/Bd_Upazila_and_City_Thana_Poly_2017_553.shp" raw/osm/bangladesh-latest.osm.pbf data
 *
 * Zones: the 2017 BBS upazila / city-thana polygons (HDX) of Dhaka district, without the five rural upazilas
 * (Dhamrai, Dohar, Keraniganj, Nawabganj, Savar) = the city thanas. Reprojected from BTM (Everest datum) to WGS84.
 * Per zone from OpenStreetMap: number and footprint area of buildings (way centroid in the zone), and street length by
 * class (segment midpoint in the zone). Areas and lengths use a local equirectangular approximation around 23.8 N
 * (error well below 1 % over the city).
 *
 * Writes data/thanas.csv and data/thanas.geojson.
 */
public class BuildZones {
    static final Set<String> RURAL = Set.of("Dhamrai", "Dohar", "Keraniganj", "Nawabganj", "Savar");
    static final double LAT0 = 23.8, MX = 111320 * Math.cos(Math.toRadians(LAT0)), MY = 110574;

    public static void main(String[] a) throws Exception {
        String shp = a[0], pbf = a[1]; Path out = Paths.get(a[2]);
        List<String> name = new ArrayList<>(), code = new ArrayList<>(); List<Geometry> geom = new ArrayList<>();
        MathTransform mt = null;
        for (SimpleFeature f : GeoFileReader.getAllFeatures(shp)) {
            if (!"Dhaka".equals(String.valueOf(f.getAttribute("DIST_NAME")))) continue;
            String n = String.valueOf(f.getAttribute("UPZ_NAME")).trim();
            if (RURAL.contains(n)) continue;
            if (mt == null) { CoordinateReferenceSystem src = f.getFeatureType().getCoordinateReferenceSystem(); mt = CRS.findMathTransform(src, DefaultGeographicCRS.WGS84, true); }
            Geometry g = JTS.transform((Geometry) f.getDefaultGeometry(), mt);
            name.add(n); code.add(String.valueOf(f.getAttribute("GEO_CODE"))); geom.add(g);
        }
        Envelope env = new Envelope(); for (Geometry g : geom) env.expandToInclude(g.getEnvelopeInternal());
        System.out.printf(Locale.ROOT, "city thanas: %d, envelope lon %.3f-%.3f lat %.3f-%.3f%n", name.size(), env.getMinX(), env.getMaxX(), env.getMinY(), env.getMaxY());
        STRtree tree = new STRtree();
        for (int i = 0; i < geom.size(); i++) tree.insert(geom.get(i).getEnvelopeInternal(), new Object[]{i, PreparedGeometryFactory.prepare(geom.get(i))});
        tree.build();
        GeometryFactory gf = new GeometryFactory();

        int nz = name.size();
        double[] bArea = new double[nz]; int[] bCount = new int[nz];
        String[] cls = {"residential", "living_street", "service", "unclassified", "tertiary", "secondary", "primary", "trunk", "other"};
        double[][] roadKm = new double[nz][cls.length];

        // pass 1: nodes inside the envelope (PBF nodes are sorted by id)
        long[] ids = new long[1 << 22]; float[] lon = new float[ids.length], lat = new float[ids.length]; int nn = 0;
        // pass 2 needs node coords; we read the file once, keeping nodes then processing ways as they come (ways follow nodes)
        for (EntityContainer c : new PbfIterator(new FileInputStream(pbf), false)) {
            if (c.getType() == EntityType.Node) {
                OsmNode n = (OsmNode) c.getEntity();
                if (n.getLongitude() < env.getMinX() || n.getLongitude() > env.getMaxX() || n.getLatitude() < env.getMinY() || n.getLatitude() > env.getMaxY()) continue;
                if (nn == ids.length) { ids = Arrays.copyOf(ids, nn * 2); lon = Arrays.copyOf(lon, nn * 2); lat = Arrays.copyOf(lat, nn * 2); }
                ids[nn] = n.getId(); lon[nn] = (float) n.getLongitude(); lat[nn] = (float) n.getLatitude(); nn++;
            } else if (c.getType() == EntityType.Way) {
                OsmWay w = (OsmWay) c.getEntity();
                Map<String, String> t = OsmModelUtil.getTagsAsMap(w);
                boolean bld = t.containsKey("building"), hw = t.containsKey("highway");
                if (!bld && !hw) continue;
                int k = w.getNumberOfNodes(); double[] x = new double[k], y = new double[k]; boolean ok = true;
                for (int i = 0; i < k; i++) { int p = Arrays.binarySearch(ids, 0, nn, w.getNodeId(i)); if (p < 0) { ok = false; break; } x[i] = lon[p]; y[i] = lat[p]; }
                if (!ok || k < 2) continue;
                if (bld && k >= 4) {
                    double ar = 0, cx = 0, cy = 0;
                    for (int i = 0; i < k - 1; i++) { double xi = x[i] * MX, yi = y[i] * MY, xj = x[i + 1] * MX, yj = y[i + 1] * MY; double cr = xi * yj - xj * yi; ar += cr; cx += (xi + xj) * cr; cy += (yi + yj) * cr; }
                    if (Math.abs(ar) < 1e-6) continue;
                    cx /= (3 * ar); cy /= (3 * ar); ar = Math.abs(ar) / 2;
                    int z = zone(tree, gf, cx / MX, cy / MY);
                    if (z >= 0) { bArea[z] += ar; bCount[z]++; }
                } else if (hw) {
                    String h = t.get("highway").replace("_link", "");
                    int ci = Arrays.asList(cls).indexOf(h); if (ci < 0) { if (Set.of("footway", "path", "steps", "cycleway", "pedestrian", "track", "construction", "proposed").contains(h)) continue; ci = cls.length - 1; }
                    for (int i = 0; i < k - 1; i++) {
                        double len = Math.hypot((x[i + 1] - x[i]) * MX, (y[i + 1] - y[i]) * MY) / 1000;
                        int z = zone(tree, gf, (x[i] + x[i + 1]) / 2, (y[i] + y[i + 1]) / 2);
                        if (z >= 0) roadKm[z][ci] += len;
                    }
                }
            }
        }
        System.out.println("nodes in envelope: " + nn);

        Files.createDirectories(out);
        try (PrintWriter w = new PrintWriter(Files.newBufferedWriter(out.resolve("thanas.csv")))) {
            StringBuilder h = new StringBuilder("thana,geo_code,area_km2,buildings,building_footprint_km2");
            for (String c : cls) h.append(",road_km_").append(c);
            w.println(h);
            for (int z = 0; z < nz; z++) {
                Geometry g = geom.get(z); double areaKm2 = areaM2(g) / 1e6;
                StringBuilder r = new StringBuilder(String.format(Locale.ROOT, "%s,%s,%.3f,%d,%.4f", name.get(z), code.get(z), areaKm2, bCount[z], bArea[z] / 1e6));
                for (int c = 0; c < cls.length; c++) r.append(String.format(Locale.ROOT, ",%.2f", roadKm[z][c]));
                w.println(r);
            }
        }
        try (PrintWriter w = new PrintWriter(Files.newBufferedWriter(out.resolve("thanas.geojson")))) {
            w.print("{\"type\":\"FeatureCollection\",\"features\":[");
            for (int z = 0; z < nz; z++) {
                if (z > 0) w.print(",");
                Geometry g = org.locationtech.jts.simplify.TopologyPreservingSimplifier.simplify(geom.get(z), 0.0001);
                w.print("{\"type\":\"Feature\",\"properties\":{\"thana\":\"" + name.get(z) + "\",\"geo_code\":\"" + code.get(z) + "\"},\"geometry\":{\"type\":\"MultiPolygon\",\"coordinates\":[");
                for (int p = 0; p < g.getNumGeometries(); p++) {
                    if (p > 0) w.print(",");
                    Polygon poly = (Polygon) g.getGeometryN(p); w.print("[");
                    for (int r = 0; r <= poly.getNumInteriorRing(); r++) {
                        if (r > 0) w.print(",");
                        Coordinate[] cs = (r == 0 ? poly.getExteriorRing() : poly.getInteriorRingN(r - 1)).getCoordinates();
                        w.print("[");
                        for (int i = 0; i < cs.length; i++) w.printf(Locale.ROOT, "%s[%.6f,%.6f]", i > 0 ? "," : "", cs[i].x, cs[i].y);
                        w.print("]");
                    }
                    w.print("]");
                }
                w.print("]}}");
            }
            w.print("]}");
        }
        System.out.println("written data/thanas.csv, data/thanas.geojson");
    }

    static int zone(STRtree tree, GeometryFactory gf, double x, double y) {
        Point p = gf.createPoint(new Coordinate(x, y));
        for (Object o : tree.query(p.getEnvelopeInternal())) { Object[] q = (Object[]) o; if (((PreparedGeometry) q[1]).contains(p)) return (int) q[0]; }
        return -1;
    }

    static double areaM2(Geometry g) {
        double s = 0;
        for (int p = 0; p < g.getNumGeometries(); p++) {
            Polygon poly = (Polygon) g.getGeometryN(p);
            s += ring(poly.getExteriorRing().getCoordinates());
            for (int r = 0; r < poly.getNumInteriorRing(); r++) s -= ring(poly.getInteriorRingN(r).getCoordinates());
        }
        return s;
    }
    static double ring(Coordinate[] c) { double a = 0; for (int i = 0; i < c.length - 1; i++) a += c[i].x * MX * c[i + 1].y * MY - c[i + 1].x * MX * c[i].y * MY; return Math.abs(a) / 2; }
}
