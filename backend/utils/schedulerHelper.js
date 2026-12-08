/**
 * Resolve the earliest conflict-free [start, end) window for a candidate.
 * Uses half-open interval intersection (existing.start < end && existing.end > start)
 * so partial overlaps, exact overlaps, and full enclosures are all detected.
 */
export async function resolveConflictFreeWindow(
  initialStart,
  durationMinutes,
  breaksBetweenMinutes,
  findConflictFn,
  maxIterations = 500
) {
  const durationMs = durationMinutes * 60000;
  const breakMs = breaksBetweenMinutes * 60000;
  let currentStart = new Date(initialStart.getTime());
  let currentEnd = new Date(currentStart.getTime() + durationMs);
  let shifts = 0;

  let conflict = await findConflictFn(currentStart, currentEnd);
  while (conflict && shifts < maxIterations) {
    const conflictEndMs = conflict.endTime ? new Date(conflict.endTime).getTime() : currentEnd.getTime();
    const nextStartMs = Math.max(currentEnd.getTime(), conflictEndMs) + breakMs;
    currentStart = new Date(nextStartMs);
    currentEnd = new Date(currentStart.getTime() + durationMs);
    shifts += 1;
    conflict = await findConflictFn(currentStart, currentEnd);
  }

  if (conflict) {
    throw new Error('Unable to find conflict-free interview slot within iteration budget.');
  }

  return { startTime: currentStart, endTime: currentEnd, shifts };
}

/**
 * Pure interval intersection check matching MongoDB query:
 * { startTime: { $lt: slotEnd }, endTime: { $gt: slotStart } }
 */
export function intervalsOverlap(aStart, aEnd, bStart, bEnd) {
  return aStart.getTime() < bEnd.getTime() && aEnd.getTime() > bStart.getTime();
}
