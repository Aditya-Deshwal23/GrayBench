// Package feedback contains pure receipt types and clock-domain arithmetic. Clock sources
// belong to their owning runtime packages; this package never reads a clock or performs I/O.
package feedback

// PodMonoUs is a reading from one pod's monotonic clock, in microseconds.
type PodMonoUs int64

// PodDurUs is a duration measured on one pod's monotonic clock, in microseconds.
type PodDurUs int64

// PickerMonoMs is a reading from one picker's monotonic clock, in milliseconds.
type PickerMonoMs int64

// PickerDurUs is a duration measured on one picker's monotonic clock, in microseconds.
type PickerDurUs int64

// LoadgenMonoUs is a reading from the load generator's monotonic clock, in microseconds.
type LoadgenMonoUs int64

// PodClock is the owning source of pod-monotonic timestamps.
type PodClock interface {
	NowUs() PodMonoUs
}

// Sub returns the pod-clock duration from start to end.
func (end PodMonoUs) Sub(start PodMonoUs) PodDurUs { return PodDurUs(end - start) }

// Sub returns the picker-clock duration from start to end, converted from milliseconds to microseconds.
func (end PickerMonoMs) Sub(start PickerMonoMs) PickerDurUs {
	return PickerDurUs(end-start) * 1000
}

// Sub subtracts two durations measured on the same pod clock.
func (d PodDurUs) Sub(other PodDurUs) PodDurUs { return d - other }

// Sub subtracts two durations measured on the same picker clock.
func (d PickerDurUs) Sub(other PickerDurUs) PickerDurUs { return d - other }

const toleranceFloorUs PodDurUs = 1000

// PlausibleService bounds reported pod service time using the picker-side request latency.
// It is the only function where durations from distinct monotonic clock domains meet.
func PlausibleService(l PickerDurUs, w, s PodDurUs) PodDurUs {
	deltaUs := PodDurUs(l / 1000)
	if deltaUs < toleranceFloorUs {
		deltaUs = toleranceFloorUs
	}
	plausibleUs := PodDurUs(l) - w - deltaUs
	if plausibleUs < s {
		return s
	}
	return plausibleUs
}

// AcntDelta returns the modular number of admissions between readings in one pod epoch.
func AcntDelta(prev, cur uint64) uint64 { return cur - prev }
