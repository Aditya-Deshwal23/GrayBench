package svc

import "fmt"

// FeedbackMode controls testbed receipt delivery.
type FeedbackMode string

// Feedback delivery modes available to the testbed service.
const (
	FeedbackOff    FeedbackMode = "off"
	FeedbackHeader FeedbackMode = "header"
	FeedbackLog    FeedbackMode = "log"
	FeedbackBoth   FeedbackMode = "both"
)

// ParseFeedbackMode validates the CLI value for receipt delivery.
func ParseFeedbackMode(value string) (FeedbackMode, error) {
	mode := FeedbackMode(value)
	switch mode {
	case FeedbackOff, FeedbackHeader, FeedbackLog, FeedbackBoth:
		return mode, nil
	default:
		return "", fmt.Errorf("feedback mode %q: want off, header, log or both", value)
	}
}

func (m FeedbackMode) hasHeader() bool { return m == FeedbackHeader || m == FeedbackBoth }
func (m FeedbackMode) hasLog() bool    { return m == FeedbackLog || m == FeedbackBoth }
