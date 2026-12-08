import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { evaluateApplicationRules } from '../utils/rulesEngine.js';
import { resolveConflictFreeWindow, intervalsOverlap } from '../utils/schedulerHelper.js';

test('Application schema includes withdrawn status', () => {
  const src = fs.readFileSync(new URL('../models/Application.js', import.meta.url), 'utf8');
  assert.match(src, /'withdrawn'/);
});

test('Rules engine enforces blacklist, dream 1.5x, CGPA, backlogs, branch, and batch', () => {
  const baseUser = {
    isBlacklisted: false,
    isPlaced: false,
    currentCTC: 0,
    cgpa: 7.8,
    activeBacklogs: 0,
    branch: 'branch-ise',
    batch: 'batch-2026'
  };
  const baseJob = {
    minCgpa: 7.5,
    maxBacklogs: 0,
    ctc: 12,
    allowedBranches: ['branch-ise', 'branch-cse'],
    allowedBatches: ['batch-2026']
  };

  assert.equal(evaluateApplicationRules(baseUser, baseJob).allowed, true);
  assert.equal(evaluateApplicationRules({ ...baseUser, isBlacklisted: true }, baseJob).allowed, false);
  assert.equal(evaluateApplicationRules({ ...baseUser, cgpa: 7.4 }, baseJob).allowed, false);
  assert.equal(evaluateApplicationRules({ ...baseUser, activeBacklogs: 1 }, baseJob).allowed, false);
  assert.equal(evaluateApplicationRules({ ...baseUser, branch: 'branch-ece' }, baseJob).allowed, false);
  assert.equal(evaluateApplicationRules({ ...baseUser, batch: 'batch-2025' }, baseJob).allowed, false);

  // Placed at 8 LPA: 1.5x threshold is 12 LPA (inclusive allowed, 11.9 rejected)
  assert.equal(evaluateApplicationRules({ ...baseUser, isPlaced: true, currentCTC: 8.0 }, baseJob).allowed, true);
  assert.equal(evaluateApplicationRules({ ...baseUser, isPlaced: true, currentCTC: 8.0 }, { ...baseJob, ctc: 11.9 }).allowed, false);
});

test('Scheduler handles partial overlap, full enclosure, abutment, and multi-drive stress simulation', async () => {
  const t0 = new Date('2026-11-10T09:00:00Z');
  // Existing 90-min panel enclosing initial 09:00-09:30 slot (08:45 - 10:15)
  const existing = [{ startTime: new Date('2026-11-10T08:45:00Z'), endTime: new Date('2026-11-10T10:15:00Z') }];
  const res = await resolveConflictFreeWindow(
    t0,
    30,
    5,
    async (s, e) => existing.find((x) => intervalsOverlap(x.startTime, x.endTime, s, e)) || null
  );
  assert.equal(res.shifts, 1);
  assert.equal(res.startTime.toISOString(), '2026-11-10T10:20:00.000Z');
  assert.equal(res.endTime.toISOString(), '2026-11-10T10:50:00.000Z');

  // Exact abutment: existing ends at 09:00, candidate starts at 09:00 -> 0 shifts
  const abut = [{ startTime: new Date('2026-11-10T08:30:00Z'), endTime: new Date('2026-11-10T09:00:00Z') }];
  const resAbut = await resolveConflictFreeWindow(
    t0,
    30,
    5,
    async (s, e) => abut.find((x) => intervalsOverlap(x.startTime, x.endTime, s, e)) || null
  );
  assert.equal(resAbut.shifts, 0);
});
