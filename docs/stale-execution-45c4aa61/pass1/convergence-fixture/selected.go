package fixture
import "context"
func deliverySessionStateCandidate(
	session *Session,
	terminal *Terminal,
) bool {
	if session.State != starting && session.State != running {
		return false
	}
	if terminal.ExecutionID != "" && session.AgentExecutionID != "" &&
		terminal.ExecutionID != session.AgentExecutionID {
		return false
	}
	return true
}

// deliverySessionStateRuntimeIdle requires current lifecycle ownership plus an
// idle foreground boundary: the same live execution is ready for a prompt, no
// turn is open, and no first-prompt dispatch is pending.
func (s *Service) deliverySessionStateRuntimeIdle(ctx context.Context, session *Session) bool {
	if s.agentManager == nil || session.AgentExecutionID == "" || s.isInitialTaskBriefDispatchPending(session.ID) {
		return false
	}
	executionID, err := s.agentManager.GetExecutionIDForSession(ctx, session.ID)
	if err != nil || executionID == "" || executionID != session.AgentExecutionID {
		return false
	}
	if !s.agentManager.IsAgentReadyForPrompt(ctx, session.ID) {
		return false
	}
	if turnID, err := s.peekActiveTurnID(ctx, session.ID); err != nil || turnID != "" {
		return false
	}
	return true
}
