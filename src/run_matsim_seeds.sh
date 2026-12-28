#!/bin/bash
# Seed sensitivity of the MATSim agent model (reviewer request): rebuild the synthetic plans with another random seed and
# repeat the full chain of README Step 4 (build -> run1 -> schedule calibration -> rebuild -> run2) in matsim/seed_<k>/.
# The original run (seed 20261226, matsim/run2) is not touched. Usage: bash src/run_matsim_seeds.sh 1 2
set -e
cd "$(dirname "$0")/.."
JAR=../matsim-example-project/matsim-example-project-0.0.1-SNAPSHOT.jar
for k in "$@"; do
  SEED=$((20261226 + k)); D=data/matsim_seed_$k; M=matsim/seed_$k
  export MATSIM_DATA=$D
  echo "=== seed $SEED ($(date))"
  python src/matsim_build_plans.py 0.01 $SEED
  java -Xmx24g -cp $JAR src/BuildDhakaScenario.java raw/osm/bangladesh-latest.osm.pbf $D $M/scenario 1.0
  sed -i "s/name=\"randomSeed\" value=\"[0-9]*\"/name=\"randomSeed\" value=\"$SEED\"/" $M/scenario/config.xml
  java -Xmx24g -cp $JAR src/RunDhakaEasybike.java $M/scenario/config.xml $M/run1
  python src/matsim_calibrate_schedule.py $M/run1
  java -Xmx24g -cp $JAR src/BuildDhakaScenario.java raw/osm/bangladesh-latest.osm.pbf $D $M/scenario 1.0
  sed -i "s/name=\"randomSeed\" value=\"[0-9]*\"/name=\"randomSeed\" value=\"$SEED\"/" $M/scenario/config.xml
  java -Xmx24g -cp $JAR src/RunDhakaEasybike.java $M/scenario/config.xml $M/run2
  echo "=== seed $SEED done ($(date))"
done
