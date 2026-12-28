import org.matsim.api.core.v01.Id;
import org.matsim.api.core.v01.Scenario;
import org.matsim.api.core.v01.population.Person;
import org.matsim.contrib.ev.EvConfigGroup;
import org.matsim.contrib.ev.EvModule;
import org.matsim.contrib.ev.EvUnits;
import org.matsim.contrib.ev.charging.*;
import org.matsim.contrib.ev.discharging.*;
import org.matsim.api.core.v01.population.Activity;
import org.matsim.api.core.v01.population.PlanElement;
import org.matsim.core.config.Config;
import org.matsim.core.config.groups.ControllerConfigGroup;
import org.matsim.core.config.groups.ScoringConfigGroup;
import org.matsim.core.controler.listener.BeforeMobsimListener;
import org.matsim.core.config.ConfigUtils;
import org.matsim.core.controler.AbstractModule;
import org.matsim.core.controler.Controler;
import org.matsim.core.controler.OutputDirectoryHierarchy;
import org.matsim.core.controler.events.IterationEndsEvent;
import org.matsim.core.controler.listener.IterationEndsListener;
import org.matsim.core.scenario.ScenarioUtils;

import java.io.PrintWriter;
import java.nio.file.*;
import java.util.*;

/**
 * Runs the synthetic Dhaka easy-bike scenario with the MATSim ev contrib.
 *   java -Xmx24g -cp ..\matsim-example-project\matsim-example-project-0.0.1-SNAPSHOT.jar src/RunDhakaEasybike.java matsim/scenario/config.xml matsim/output
 * Driving: constant 0.0785 kWh/km from the battery (ASSUMPTION: 9.32 kWh/day at the meter, Hasan 2020 / Awal 2019, x 0.80 charger efficiency / about 95 km/day, Khan 2022).
 * Charging: battery-side power follows the overnight curve measured by Fattah (2018), as a function of state of charge,
 * capped by the 1.6 kW plug. Grid power = battery power / 0.80 (applied in the analysis).
 * Writes charging_profile.csv (5-min bins, kW at the battery, simulated sample) and charging_by_thana.csv.
 */
public class RunDhakaEasybike {
    static final double KWH_PER_M = 0.0785 / 1000;
    // Fattah 2018 hourly DC power (kW), indexed by the state of charge at the start of each hour (cumulative energy / 9.05 kWh)
    static final double[] SOC = {0.0, 0.124, 0.237, 0.346, 0.462, 0.570, 0.680, 0.781, 0.870, 0.940, 1.0};
    static final double[] KW = {1.124, 1.017, 0.990, 1.052, 0.977, 0.993, 0.917, 0.809, 0.635, 0.539, 0.539};
    static final String CHARGE_ACT = "garage charging interaction";
    static final int BIN = 300, NBIN = 40 * 3600 / BIN + 1;

    static double curveKw(double soc) {
        if (soc <= 0) return KW[0];
        for (int i = 1; i < SOC.length; i++)
            if (soc <= SOC[i]) return KW[i - 1] + (KW[i] - KW[i - 1]) * (soc - SOC[i - 1]) / (SOC[i] - SOC[i - 1]);
        return KW[KW.length - 1];
    }

    public static void main(String[] a) {
        Config config = ConfigUtils.loadConfig(a[0], new EvConfigGroup());
        config.controller().setOutputDirectory(a[1]);
        config.controller().setOverwriteFileSetting(OutputDirectoryHierarchy.OverwriteFileSetting.deleteDirectoryIfExists);
        config.controller().setCompressionType(ControllerConfigGroup.CompressionType.gzip);
        // the overnight garage stop is turned into the ev contrib's charging activity after routing (see below)
        ScoringConfigGroup.ActivityParams cp = new ScoringConfigGroup.ActivityParams(CHARGE_ACT);
        cp.setTypicalDuration(10 * 3600);
        config.scoring().addActivityParams(cp);
        Scenario scenario = ScenarioUtils.loadScenario(config);
        Map<String, String> thana = new HashMap<>();
        for (Person p : scenario.getPopulation().getPersons().values())
            thana.put(p.getId().toString(), String.valueOf(p.getAttributes().getAttribute("thana")));

        Controler controler = new Controler(scenario);
        controler.addOverridingModule(AbstractModule.override(List.of(new EvModule()), new AbstractModule() {
            @Override public void install() {
                bind(DriveEnergyConsumption.Factory.class).toInstance(ev -> (link, travelTime, linkEnterTime) -> link.getLength() * KWH_PER_M * EvUnits.J_PER_kWh);
                bind(AuxEnergyConsumption.Factory.class).toInstance(ev -> (beginTime, duration, linkId) -> 0.0);
                bind(ChargingPower.Factory.class).toInstance(ev -> charger ->
                        ev.getBattery().getSoc() >= 0.999 ? 0.0 : Math.min(charger.getPlugPower(), curveKw(ev.getBattery().getSoc()) * 1000));
                // stay plugged until the driver leaves in the morning (garage practice); power is 0 once full
                bind(ChargingStrategy.Factory.class).toInstance((charger, ev) -> new ChargingStrategy() {
                    public boolean isChargingCompleted() { return false; }
                    public double calcRemainingEnergyToCharge() { return Math.max(0, ev.getBattery().getCapacity() - ev.getBattery().getCharge()); }
                    public double calcRemainingTimeToCharge() {
                        double pw = Math.min(charger.getPlugPower(), curveKw(ev.getBattery().getSoc()) * 1000);
                        return pw > 0 ? calcRemainingEnergyToCharge() / pw : 0; }
                });
                Recorder rec = new Recorder(thana, a[1]);
                addEventHandlerBinding().toInstance(rec);
                addControllerListenerBinding().toInstance(rec);
                // ev contrib plugs in only at activities ending in " charging interaction"; routing would drop such stage
                // activities, so rename the overnight garage activity after routing, just before the mobsim starts
                if (System.getenv("NOCHARGE") == null) addControllerListenerBinding().toInstance((BeforeMobsimListener) e -> {
                    for (Person p : scenario.getPopulation().getPersons().values())
                        for (PlanElement pe : p.getSelectedPlan().getPlanElements())
                            if (pe instanceof Activity act && act.getType().equals("garage charging")) act.setType(CHARGE_ACT);
                });
            }
        }));
        controler.run();
    }

    static class Recorder implements EnergyChargedEventHandler, MissingEnergyEventHandler, IterationEndsListener {
        final Map<String, String> thana; final String out;
        final double[] kwh = new double[NBIN];
        final Map<String, double[]> byThana = new TreeMap<>();
        final Set<String> empty = new HashSet<>();
        Recorder(Map<String, String> thana, String out) { this.thana = thana; this.out = out; }

        @Override public void handleEvent(EnergyChargedEvent e) {
            double k = e.getEnergy() / EvUnits.J_PER_kWh;
            int b = Math.min(NBIN - 1, (int) Math.max(0, (e.getTime() - 1) / BIN));
            kwh[b] += k;
            byThana.computeIfAbsent(thana.getOrDefault(e.getVehicleId().toString(), "?"), t -> new double[NBIN])[b] += k;
        }
        @Override public void handleEvent(MissingEnergyEvent e) { empty.add(e.getVehicleId().toString()); }
        @Override public void reset(int iteration) { Arrays.fill(kwh, 0); byThana.clear(); empty.clear(); }

        @Override public void notifyIterationEnds(IterationEndsEvent ev) {
            try (PrintWriter w = new PrintWriter(Files.newBufferedWriter(Path.of(out, "charging_profile.csv")));
                 PrintWriter t = new PrintWriter(Files.newBufferedWriter(Path.of(out, "charging_by_thana.csv")));
                 PrintWriter m = new PrintWriter(Files.newBufferedWriter(Path.of(out, "vehicles_ran_empty.csv")))) {
                w.println("bin_start_s,battery_kwh,battery_kw");
                for (int i = 0; i < NBIN; i++) w.printf(Locale.ROOT, "%d,%.4f,%.4f%n", i * BIN, kwh[i], kwh[i] * 3600.0 / BIN);
                t.println("thana,bin_start_s,battery_kwh");
                byThana.forEach((th, arr) -> { for (int i = 0; i < NBIN; i++) if (arr[i] > 0) t.printf(Locale.ROOT, "%s,%d,%.4f%n", th, i * BIN, arr[i]); });
                m.println("vehicle");
                empty.forEach(m::println);
            } catch (Exception x) { throw new RuntimeException(x); }
        }
    }
}
