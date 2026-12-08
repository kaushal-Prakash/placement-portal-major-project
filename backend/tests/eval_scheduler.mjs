import { performance } from 'node:perf_hooks';
import fs from 'node:fs';
import path from 'node:path';
import { resolveConflictFreeWindow, intervalsOverlap } from '../utils/schedulerHelper.js';

// Deterministic PRNG (Mulberry32) for reproducible Monte Carlo stress runs
function mulberry32(seed) {
  let t = seed >>> 0;
  return function () {
    t += 0x6D2B79F5;
    let r = Math.imul(t ^ (t >>> 15), 1 | t);
    r ^= r + Math.imul(r ^ (r >>> 7), 61 | r);
    return ((r ^ (r >>> 14)) >>> 0) / 4294967296;
  };
}

/**
 * Faithful simulation of the defective legacy scheduler (pre-fix) for comparative evaluation:
 * - Checked partial endpoint overlap without full enclosure
 * - Threw TypeError on `const currentEnd` reassignment when conflict occurred
 */
function legacyHasOverlapQuery(existingStart, existingEnd, currentStart, currentEnd) {
  const cond1 = existingStart >= currentStart && existingStart < currentEnd;
  const cond2 = existingEnd > currentStart && existingEnd <= currentEnd;
  return cond1 || cond2;
}

async function runScenario(numDrives, shortlistPerDrive, overlapProb, trials = 30) {
  const rng = mulberry32(1000 + numDrives * 100 + shortlistPerDrive + Math.round(overlapProb * 100));
  const poolSize = Math.max(shortlistPerDrive, Math.round(shortlistPerDrive / Math.max(0.1, 1 - overlapProb * 0.6)));
  const durations = [20, 30, 45, 60]; // mixed durations across companies trigger enclosure cases

  let fixedTotalSlots = 0;
  let fixedCollisions = 0;
  let fixedTotalShifts = 0;
  let fixedMakespansMin = [];
  let fixedLatenciesMs = [];

  let legacyTypeErrors = 0;
  let legacySilentEnclosures = 0;

  for (let tr = 0; tr < trials; tr++) {
    const t0 = new Date('2026-11-10T09:00:00Z');
    const candidateSlots = new Map(); // candidateId -> [{startTime, endTime}]
    let trialMakespanEnd = t0.getTime();
    let trialShifts = 0;

    // Generate per-drive shortlists with controlled cross-drive overlap
    const driveShortlists = [];
    const baseRoster = Array.from({ length: shortlistPerDrive }, (_, i) => i);
    for (let d = 0; d < numDrives; d++) {
      const candidates = [];
      for (let m = 0; m < shortlistPerDrive; m++) {
        if (d > 0 && rng() < overlapProb) {
          candidates.push(Math.floor(rng() * shortlistPerDrive));
        } else {
          candidates.push(d * shortlistPerDrive + m);
        }
      }
      driveShortlists.push([...new Set(candidates)]);
    }

    const startPerf = performance.now();

    for (let d = 0; d < numDrives; d++) {
      const durMin = durations[d % durations.length];
      const breakMin = 5;
      let currentStart = new Date(t0.getTime());

      for (const cid of driveShortlists[d]) {
        const existing = candidateSlots.get(cid) || [];

        // Check what legacy logic would have done on initial slot
        const initEnd = new Date(currentStart.getTime() + durMin * 60000);
        const legacyHit = existing.find((s) => legacyHasOverlapQuery(s.startTime, s.endTime, currentStart, initEnd));
        const trueHit = existing.find((s) => intervalsOverlap(s.startTime, s.endTime, currentStart, initEnd));
        if (legacyHit) {
          legacyTypeErrors += 1; // legacy `const currentEnd = ...` throws TypeError on conflict
        } else if (trueHit) {
          legacySilentEnclosures += 1; // legacy missed enclosing slot -> double booking!
        }

        const resolved = await resolveConflictFreeWindow(
          currentStart,
          durMin,
          breakMin,
          async (s, e) => existing.find((slot) => intervalsOverlap(slot.startTime, slot.endTime, s, e)) || null
        );

        // Verify zero overlap invariant post-assignment
        const verifyConflict = existing.some((slot) =>
          intervalsOverlap(slot.startTime, slot.endTime, resolved.startTime, resolved.endTime)
        );
        if (verifyConflict) fixedCollisions += 1;

        existing.push({ startTime: resolved.startTime, endTime: resolved.endTime });
        candidateSlots.set(cid, existing);
        fixedTotalSlots += 1;
        trialShifts += resolved.shifts;
        trialMakespanEnd = Math.max(trialMakespanEnd, resolved.endTime.getTime());

        currentStart = new Date(resolved.endTime.getTime() + breakMin * 60000);
      }
    }

    fixedLatenciesMs.push(performance.now() - startPerf);
    fixedTotalShifts += trialShifts;
    fixedMakespansMin.push((trialMakespanEnd - t0.getTime()) / 60000);
  }

  const mean = (arr) => arr.reduce((a, b) => a + b, 0) / arr.length;
  return {
    drives: numDrives,
    shortlist_per_drive: shortlistPerDrive,
    overlap_prob: overlapProb,
    trials,
    total_slots_scheduled: fixedTotalSlots,
    fixed_collisions: fixedCollisions,
    fixed_collision_rate_pct: Number(((fixedCollisions / fixedTotalSlots) * 100).toFixed(3)),
    legacy_crashes_or_missed_enclosures: legacyTypeErrors + legacySilentEnclosures,
    legacy_type_errors: legacyTypeErrors,
    legacy_missed_enclosures: legacySilentEnclosures,
    legacy_failure_rate_pct: Number((((legacyTypeErrors + legacySilentEnclosures) / fixedTotalSlots) * 100).toFixed(2)),
    mean_shifts_per_trial: Number((fixedTotalShifts / trials).toFixed(2)),
    mean_makespan_hours: Number((mean(fixedMakespansMin) / 60.0).toFixed(2)),
    mean_compute_ms: Number(mean(fixedLatenciesMs).toFixed(2)),
  };
}

const configs = [
  [3, 25, 0.15],
  [3, 25, 0.35],
  [5, 40, 0.25],
  [5, 40, 0.45],
  [6, 60, 0.30],
];

const results = [];
for (const [k, m, p] of configs) {
  results.push(await runScenario(k, m, p, 30));
}

const outPath = path.resolve(new URL('.', import.meta.url).pathname, '../../ai/eval/results_scheduler.json');
fs.writeFileSync(outPath, JSON.stringify({ scenarios: results }, null, 2));
console.log(JSON.stringify({ scenarios: results }, null, 2));
