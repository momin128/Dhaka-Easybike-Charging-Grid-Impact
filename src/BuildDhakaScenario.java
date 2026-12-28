import org.matsim.api.core.v01.*;
import org.matsim.api.core.v01.network.*;
import org.matsim.api.core.v01.population.*;
import org.matsim.contrib.ev.EvConfigGroup;
import org.matsim.contrib.ev.fleet.ElectricFleetUtils;
import org.matsim.contrib.ev.infrastructure.*;
import org.matsim.contrib.osm.networkReader.LinkProperties;
import org.matsim.contrib.osm.networkReader.SupersonicOsmNetworkReader;
import org.matsim.core.config.*;
import org.matsim.core.config.groups.*;
import org.matsim.core.network.NetworkUtils;
import org.matsim.core.network.algorithms.NetworkCleaner;
import org.matsim.core.population.PopulationUtils;
import org.matsim.core.utils.geometry.CoordinateTransformation;
import org.matsim.core.utils.geometry.transformations.TransformationFactory;
import org.matsim.vehicles.*;

import java.io.*;
import java.nio.file.*;
import java.util.*;

/**
 * Synthetic MATSim easy-bike scenario for Dhaka: network from OSM, plans from data/matsim/*.csv (src/matsim_build_plans.py),
 * electric vehicles and one garage charger per vehicle.
 *
 * Primary roads are included (easy bikes are banned from major roads but cross and use them in practice: ASSUMPTION);
 * without them routes detour by about 1.8x. Activities are snapped onto the nearest road link (no walk access legs).
 * Usage (from the repository root):
 *   java -Xmx20g -cp ..\matsim-example-project\matsim-example-project-0.0.1-SNAPSHOT.jar src/BuildDhakaScenario.java
 *        raw/osm/bangladesh-latest.osm.pbf data/matsim matsim/scenario 0.01
 * CRS EPSG:32646 (UTM 46N). Network: OSM primary, secondary, tertiary, unclassified, residential and living streets inside the city
 * (kept off trunks and motorways: Khan et al. 2022); speed capped at 25 km/h.
 * Vehicle: 5 x 12 V 140 Ah lead-acid = 8.4 kWh (Fattah 2018); 0.0785 kWh/km from the battery (ASSUMPTION: 9.32 kWh grid x 0.80 / 95 km);
 * garage charger 1.6 kW (ASSUMPTION, above the 1.13 kW peak measured by Fattah 2018).
 */
public class BuildDhakaScenario {
    static final String CRS = "EPSG:32646";
    static final double MAX_SPEED = 25 / 3.6, BATTERY_KWH = 8.4, KWH_PER_M = 0.0785 / 1000, PLUG_KW = 1.6, INITIAL_SOC = 0.95;

    public static void main(String[] a) throws Exception {
        Path pbf = Path.of(a[0]), in = Path.of(a[1]), out = Path.of(a[2]);
        double sample = Double.parseDouble(a[3]);
        Files.createDirectories(out);
        CoordinateTransformation ct = TransformationFactory.getCoordinateTransformation(TransformationFactory.WGS84, CRS);

        // ---------- network ----------
        Path netFile = out.resolve("network.xml.gz");
        Network network;
        if (Files.exists(netFile)) {
            network = NetworkUtils.readNetwork(netFile.toString());
        } else {
            Coord lo = ct.transform(new Coord(90.31, 23.645)), hi = ct.transform(new Coord(90.54, 23.92));
            network = new SupersonicOsmNetworkReader.Builder()
                    .setCoordinateTransformation(ct)
                    .setIncludeLinkAtCoordWithHierarchy((c, level) -> level >= LinkProperties.LEVEL_PRIMARY && level <= LinkProperties.LEVEL_LIVING_STREET
                            && c.getX() >= lo.getX() && c.getX() <= hi.getX() && c.getY() >= lo.getY() && c.getY() <= hi.getY())
                    .setAfterLinkCreated((link, tags, dir) -> {
                        link.setAllowedModes(Set.of(TransportMode.car));
                        link.setFreespeed(Math.min(link.getFreespeed(), MAX_SPEED));
                        String hw = tags.getOrDefault("highway", "");
                        link.getAttributes().putAttribute("type", hw);
                    })
                    .build()
                    .read(pbf);
            new NetworkCleaner().run(network);
            NetworkUtils.writeNetwork(network, netFile.toString());
        }
        System.out.printf("network: %d nodes, %d links%n", network.getNodes().size(), network.getLinks().size());

        // ---------- plans ----------
        Population pop = PopulationUtils.createPopulation(ConfigUtils.createConfig());
        PopulationFactory pf = pop.getFactory();
        Map<String, List<String[]>> stops = new HashMap<>();
        try (BufferedReader r = Files.newBufferedReader(in.resolve("stops.csv"))) {
            r.readLine();
            for (String l; (l = r.readLine()) != null; ) { String[] s = l.split(","); stops.computeIfAbsent(s[0], k -> new ArrayList<>()).add(s); }
        }
        Vehicles vehicles = VehicleUtils.createVehiclesContainer();
        VehicleType vt = VehicleUtils.createVehicleType(Id.create("easybike", VehicleType.class));
        vt.setMaximumVelocity(MAX_SPEED); vt.setPcuEquivalents(0.5); vt.setLength(3.0); vt.setNetworkMode(TransportMode.car);
        ElectricFleetUtils.setElectricVehicleType(vt);
        VehicleUtils.setEnergyCapacity(vt.getEngineInformation(), BATTERY_KWH);
        VehicleUtils.setEnergyConsumptionKWhPerMeter(vt.getEngineInformation(), KWH_PER_M);
        ElectricFleetUtils.setChargerTypes(vt, List.of("garage"));
        vehicles.addVehicleType(vt);
        ChargingInfrastructureSpecification chargers = new ChargingInfrastructureSpecificationDefaultImpl();

        Map<Id<Link>, Integer> plugsPerLink = new LinkedHashMap<>();
        int n = 0;
        try (BufferedReader r = Files.newBufferedReader(in.resolve("agents.csv"))) {
            r.readLine();
            for (String l; (l = r.readLine()) != null; ) {
                String[] s = l.split(",");
                String id = s[0];
                Coord g = ct.transform(new Coord(Double.parseDouble(s[2]), Double.parseDouble(s[3])));
                Link gl = NetworkUtils.getNearestLink(network, g);
                Person p = pf.createPerson(Id.createPersonId(id));
                p.getAttributes().putAttribute("thana", s[1]);
                Plan plan = pf.createPlan();
                Coord gc = gl.getCoord();
                Activity h = pf.createActivityFromLinkId("garage", gl.getId()); h.setCoord(gc); h.setEndTime(Double.parseDouble(s[4]));
                plan.addActivity(h);
                for (String[] st : stops.get(id)) {
                    plan.addLeg(pf.createLeg(TransportMode.car));
                    Link sl = NetworkUtils.getNearestLink(network, ct.transform(new Coord(Double.parseDouble(st[2]), Double.parseDouble(st[3]))));
                    Activity a1 = pf.createActivityFromLinkId("stop", sl.getId()); a1.setCoord(sl.getCoord());
                    a1.setMaximumDuration(Double.parseDouble(st[4]));
                    plan.addActivity(a1);
                }
                plan.addLeg(pf.createLeg(TransportMode.car));
                // overnight stay = planned morning departure - planned return; a duration, so a late return shifts it instead of cutting it
                Activity c = pf.createActivityFromLinkId("garage charging", gl.getId()); c.setCoord(gc);
                c.setMaximumDuration(Double.parseDouble(s[6]) - Double.parseDouble(s[5]));
                plan.addActivity(c);
                plan.addLeg(pf.createLeg(TransportMode.car));
                Link fl = NetworkUtils.getNearestLink(network, ct.transform(new Coord(Double.parseDouble(stops.get(id).get(0)[2]), Double.parseDouble(stops.get(id).get(0)[3]))));
                Activity e = pf.createActivityFromLinkId("stop", fl.getId()); e.setCoord(fl.getCoord());
                plan.addActivity(e);
                p.addPlan(plan); pop.addPerson(p);
                Vehicle v = VehicleUtils.createVehicle(Id.createVehicleId(id), vt);
                ElectricFleetUtils.setInitialSoc(v, INITIAL_SOC);
                vehicles.addVehicle(v);
                VehicleUtils.insertVehicleIdsIntoPersonAttributes(p, Map.of(TransportMode.car, v.getId()));
                plugsPerLink.merge(gl.getId(), 1, Integer::sum);
                n++;
            }
        }
        // one garage charger per link, one plug per vehicle parked there (so no vehicle queues for another's plug)
        plugsPerLink.forEach((l, k) -> chargers.addChargerSpecification(ImmutableChargerSpecification.newBuilder()
                .id(Id.create("garage_" + l, Charger.class)).linkId(l).chargerType("garage")
                .plugPower(PLUG_KW * 1000).plugCount(k).build()));
        PopulationUtils.writePopulation(pop, out.resolve("plans.xml.gz").toString());
        new MatsimVehicleWriter(vehicles).writeFile(out.resolve("vehicles.xml.gz").toString());
        new ChargerWriter(chargers.getChargerSpecifications().values().stream()).write(out.resolve("chargers.xml.gz").toString());

        // ---------- config ----------
        Config config = ConfigUtils.createConfig(new EvConfigGroup());
        config.global().setCoordinateSystem(CRS);
        config.global().setNumberOfThreads(16);
        config.network().setInputFile("network.xml.gz");
        config.plans().setInputFile("plans.xml.gz");
        config.vehicles().setVehiclesFile("vehicles.xml.gz");
        EvConfigGroup ev = (EvConfigGroup) config.getModules().get(EvConfigGroup.GROUP_NAME);
        ev.setChargersFile("chargers.xml.gz");
        ev.setChargeTimeStep(300);
        ev.setWriteChargingActivitiesInterval(1);
        ev.setWriteVehicleSocInterval(1);
        ev.setWriteVehicleTrajectoriesInterval(0);
        config.controller().setOutputDirectory("output");
        config.controller().setOverwriteFileSetting(org.matsim.core.controler.OutputDirectoryHierarchy.OverwriteFileSetting.deleteDirectoryIfExists);
        config.controller().setLastIteration(0);
        config.controller().setWriteEventsInterval(1);
        config.qsim().setStartTime(0);
        config.qsim().setEndTime(40 * 3600);
        config.qsim().setFlowCapFactor(sample);
        config.qsim().setStorageCapFactor(sample);
        config.qsim().setVehiclesSource(QSimConfigGroup.VehiclesSource.fromVehiclesData);
        config.qsim().setNumberOfThreads(8);
        for (String t : List.of("garage", "garage charging", "stop")) {
            ScoringConfigGroup.ActivityParams ap = new ScoringConfigGroup.ActivityParams(t);
            ap.setTypicalDuration(t.equals("stop") ? 1200 : 10 * 3600);
            config.scoring().addActivityParams(ap);
        }
        new ConfigWriter(config).write(out.resolve("config.xml").toString());
        System.out.printf("agents: %d, charger sites: %d -> %s%n", n, plugsPerLink.size(), out);
    }
}
