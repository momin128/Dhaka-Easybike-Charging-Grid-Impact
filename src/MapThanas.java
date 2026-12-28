import java.awt.*;
import java.awt.geom.*;
import java.awt.image.BufferedImage;
import java.nio.file.*;
import java.util.*;
import java.util.List;
import javax.imageio.ImageIO;

/**
 * Choropleth maps of Dhaka city thanas (PNG) from data/thanas.geojson and output/thana_results.csv.
 * Usage (from the repository root): java src/MapThanas.java [results.csv peak_map.png "subtitle" breaks]
 * Default: output/thana_results.csv (assumed-timing model). Survey-based model:
 *   java src/MapThanas.java output/survey_model/thana_results.csv output/survey_model/fig_thana_peak_density.png "..." 2,4,8,12,16
 * Writes output/fig_thana_population_density.png and output/fig_thana_peak_density.png
 */
public class MapThanas {
    static double minX = 1e9, maxX = -1e9, minY = 1e9, maxY = -1e9, sx, sy; static int W = 1000, H, TOP = 80;
    static final double KX = Math.cos(Math.toRadians(23.8));

    public static void main(String[] args) throws Exception {
        String gj = Files.readString(Path.of("data/thanas.geojson"));
        Map<String, List<double[][]>> rings = new LinkedHashMap<>();
        for (String feat : gj.split("\\{\"type\":\"Feature\"")) {
            int i = feat.indexOf("\"thana\":\""); if (i < 0) continue;
            String name = feat.substring(i + 9, feat.indexOf('"', i + 9));
            List<double[][]> rs = new ArrayList<>();
            java.util.regex.Matcher m = java.util.regex.Pattern.compile("\\[(\\[[-0-9.]+,[-0-9.]+\\](?:,\\[[-0-9.]+,[-0-9.]+\\])*)\\]").matcher(feat);
            while (m.find()) {
                String[] pts = m.group(1).replace("[", "").split("\\],?");
                double[][] r = new double[pts.length][2];
                for (int k = 0; k < pts.length; k++) { String[] xy = pts[k].replace("]", "").split(","); r[k][0] = Double.parseDouble(xy[0]); r[k][1] = Double.parseDouble(xy[1]);
                    minX = Math.min(minX, r[k][0]); maxX = Math.max(maxX, r[k][0]); minY = Math.min(minY, r[k][1]); maxY = Math.max(maxY, r[k][1]); }
                rs.add(r);
            }
            rings.put(name, rs);
        }
        sx = W / ((maxX - minX) * KX); H = (int) Math.round((maxY - minY) * sx);
        String inCsv = args.length > 0 ? args[0] : "output/thana_results.csv";
        List<String> lines = Files.readAllLines(Path.of(inCsv));
        List<String> hd = Arrays.asList(lines.get(0).split(","));
        Map<String, Map<String, String>> res = new HashMap<>();
        for (String l : lines.subList(1, lines.size())) {
            List<String> c = splitCsv(l); Map<String, String> r = new HashMap<>();
            for (int k = 0; k < hd.size(); k++) r.put(hd.get(k), c.get(k));
            res.put(r.get("thana"), r);
        }
        map(rings, res, "density_per_km2", 1, new double[]{10000, 20000, 40000, 60000, 80000}, "Population density 2022 (people per km²)",
            "Census 2022 (BBS via citypopulation.de) mapped to the 2017 city-thana polygons (HDX); new thanas added to their parent thana",
            new String[]{"< 10k", "10-20k", "20-40k", "40-60k", "60-80k", "> 80k"}, "output/fig_thana_population_density.png");
        double[] br = {1, 2, 4, 6, 8};
        if (args.length > 3) { String[] b = args[3].split(","); br = new double[b.length]; for (int k = 0; k < b.length; k++) br[k] = Double.parseDouble(b[k]); }
        String[] lb = new String[br.length + 1];
        lb[0] = "< " + fmt(br[0]); for (int k = 1; k < br.length; k++) lb[k] = fmt(br[k - 1]) + "-" + fmt(br[k]); lb[br.length] = "> " + fmt(br[br.length - 1]) + " MW/km²";
        map(rings, res, "peak_MW_per_km2_population", 1, br, "Easy-bike charging peak per km² (MW/km², central case, fleet allocated by population)",
            args.length > 2 ? args[2] : "2 million vehicles (CPD 2025), 90 % charging, 7 kWh over 11 h, plug-in 21:00-24:00 (data/parameters.csv)",
            lb, args.length > 1 ? args[1] : "output/fig_thana_peak_density.png");
    }

    static String fmt(double v) { return v == Math.rint(v) ? String.valueOf((long) v) : String.valueOf(v);
    }

    static void map(Map<String, List<double[][]>> rings, Map<String, Map<String, String>> res, String col, double mult, double[] br, String title, String sub, String[] labels, String file) throws Exception {
        Color[] cols = {new Color(0xFDE9B8), new Color(0xFBC46A), new Color(0xF28E2B), new Color(0xD1495B), new Color(0x8E2C6B), new Color(0x3B1C4A)};
        BufferedImage img = new BufferedImage(W, TOP + H + 130, BufferedImage.TYPE_INT_RGB);
        Graphics2D g = img.createGraphics();
        g.setRenderingHint(RenderingHints.KEY_ANTIALIASING, RenderingHints.VALUE_ANTIALIAS_ON);
        g.setRenderingHint(RenderingHints.KEY_TEXT_ANTIALIASING, RenderingHints.VALUE_TEXT_ANTIALIAS_ON);
        g.setColor(Color.WHITE); g.fillRect(0, 0, img.getWidth(), img.getHeight());
        g.setColor(new Color(0x222222)); g.setFont(new Font("SansSerif", Font.BOLD, 22)); g.drawString(title, 12, 32);
        g.setColor(new Color(0x666666)); g.setFont(new Font("SansSerif", Font.PLAIN, 14)); g.drawString(sub, 12, 58);
        List<Object[]> lab = new ArrayList<>();
        for (var e : rings.entrySet()) {
            Map<String, String> r = res.get(e.getKey()); double v = r == null ? 0 : Double.parseDouble(r.get(col)) * mult;
            Path2D.Double p = new Path2D.Double(Path2D.WIND_EVEN_ODD); double cx = 0, cy = 0; int n = 0;
            for (double[][] ring : e.getValue()) { for (int k = 0; k < ring.length; k++) { double x = px(ring[k][0]), y = TOP + py(ring[k][1]); if (k == 0) p.moveTo(x, y); else p.lineTo(x, y); cx += x; cy += y; n++; } p.closePath(); }
            int b = 0; while (b < br.length && v >= br[b]) b++;
            g.setColor(cols[b]); g.fill(p); g.setColor(Color.WHITE); g.setStroke(new BasicStroke(1.2f)); g.draw(p);
            lab.add(new Object[]{e.getKey().replace(" (Dhaka)", "").replace(" Thana", ""), cx / n, cy / n});
        }
        g.setFont(new Font("SansSerif", Font.BOLD, 11));
        for (Object[] o : lab) {
            String t = (String) o[0]; int w = g.getFontMetrics().stringWidth(t);
            Shape sh = new java.awt.font.TextLayout(t, g.getFont(), g.getFontRenderContext()).getOutline(AffineTransform.getTranslateInstance((double) o[1] - w / 2.0, (double) o[2] + 4));
            g.setColor(new Color(255, 255, 255, 220)); g.setStroke(new BasicStroke(3f)); g.draw(sh); g.setColor(new Color(0x1A1A1A)); g.fill(sh);
        }
        int x = 16, y = TOP + H + 40; g.setFont(new Font("SansSerif", Font.PLAIN, 16));
        for (int i = 0; i < cols.length; i++) { g.setColor(cols[i]); g.fillRect(x, y - 15, 26, 18); g.setColor(new Color(0x222222)); g.drawString(labels[i], x + 34, y); x += 34 + g.getFontMetrics().stringWidth(labels[i]) + 26; }
        g.setColor(new Color(0x666666)); g.setFont(new Font("SansSerif", Font.PLAIN, 13));
        g.drawString("Boundaries: BBS 2017 upazila / city thana polygons (HDX), 42 city thanas, 302 km². Map drawn with src/MapThanas.java.", 16, y + 40);
        g.dispose(); ImageIO.write(img, "png", Path.of(file).toFile()); System.out.println("written " + file);
    }
    static double px(double lon) { return (lon - minX) * KX * sx; }
    static double py(double lat) { return (maxY - lat) * sx; }
    static List<String> splitCsv(String l) { List<String> o = new ArrayList<>(); StringBuilder b = new StringBuilder(); boolean q = false; for (char ch : l.toCharArray()) { if (ch == '"') q = !q; else if (ch == ',' && !q) { o.add(b.toString()); b.setLength(0); } else b.append(ch); } o.add(b.toString()); return o; }
}
