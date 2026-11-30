package splitsecondstopwatch

import (
	"errors"
	"fmt"
	"time"
)

type stopwatchState uint8

const (
	stateReady stopwatchState = iota
	stateRunning
	stateStopped
)

func (s stopwatchState) String() string {
	switch s {
	case stateReady:
		return "ready"
	case stateRunning:
		return "running"
	case stateStopped:
		return "stopped"
	default:
		return ""
	}
}

func parseDurationHMS(raw string) time.Duration {
	var h, m, s int
	_, _ = fmt.Sscanf(raw, "%d:%d:%d", &h, &m, &s)
	return time.Duration(h)*time.Hour + time.Duration(m)*time.Minute + time.Duration(s)*time.Second
}

func formatDurationHMS(d time.Duration) string {
	h := d / time.Hour
	m := (d % time.Hour) / time.Minute
	s := (d % time.Minute) / time.Second
	return fmt.Sprintf("%02d:%02d:%02d", h, m, s)
}

type SplitSecondStopwatch struct {
	state      stopwatchState
	currentLap time.Duration
	laps       []time.Duration
}

func NewSplitSecondStopwatch() *SplitSecondStopwatch {
	return &SplitSecondStopwatch{
		state: stateReady,
		laps:  []time.Duration{},
	}
}

func (sss *SplitSecondStopwatch) Start() error {
	if sss.state == stateRunning {
		return errors.New("cannot start an already running stopwatch")
	}
	sss.state = stateRunning
	return nil
}

func (sss *SplitSecondStopwatch) Stop() error {
	if sss.state != stateRunning {
		return errors.New("cannot stop a stopwatch that is not running")
	}
	sss.state = stateStopped
	return nil
}

func (sss *SplitSecondStopwatch) Reset() error {
	if sss.state != stateStopped {
		return errors.New("cannot reset a stopwatch that is not stopped")
	}
	sss.state = stateReady
	sss.currentLap = 0
	sss.laps = []time.Duration{}
	return nil
}

func (sss *SplitSecondStopwatch) Lap() error {
	if sss.state != stateRunning {
		return errors.New("cannot lap a stopwatch that is not running")
	}
	sss.laps = append(sss.laps, sss.currentLap)
	sss.currentLap = 0
	return nil
}

func (sss *SplitSecondStopwatch) AdvanceTime(by string) {
	if sss.state == stateRunning {
		sss.currentLap += parseDurationHMS(by)
	}
}

func (sss *SplitSecondStopwatch) State() string {
	return sss.state.String()
}

func (sss *SplitSecondStopwatch) CurrentLap() string {
	return formatDurationHMS(sss.currentLap)
}

func (sss *SplitSecondStopwatch) Total() string {
	total := sss.currentLap
	for _, lap := range sss.laps {
		total += lap
	}
	return formatDurationHMS(total)
}

func (sss *SplitSecondStopwatch) PreviousLaps() []string {
	out := make([]string, len(sss.laps))
	for i, lap := range sss.laps {
		out[i] = formatDurationHMS(lap)
	}
	return out
}
