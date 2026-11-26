package fixture
import "context"
import "fmt"
func (s *Service) streamEventIsStalePrompt(payload *AgentStreamEventPayload) bool {
	if payload == nil || payload.Data == nil || payload.Data.PromptGeneration == 0 {
		return false
	}
	generationOwner, ok := s.agentManager.(interface {
		OwnsPromptGeneration(sessionID, executionID string, generation uint64) bool
	})
	if !ok {
		return false
	}
	executionID := payload.ExecutionID
	if executionID == "" {
		executionID = payload.AgentID
	}
	return !generationOwner.OwnsPromptGeneration(
		payload.SessionID, executionID, payload.Data.PromptGeneration,
	)
}

func (s *Service) completeTurnForStreamEvent(
	ctx context.Context,
	payload *AgentStreamEventPayload,
	capturedTurnIDs ...string,
) {
	if payload == nil {
		return
	}
	var capturedTurnID string
	if len(capturedTurnIDs) > 0 {
		capturedTurnID = capturedTurnIDs[0]
	}
	s.reconcileCIAutoFixTurnBeforeCompletion(ctx, payload.TaskID, payload.SessionID, capturedTurnID)
	if capturedTurnID != "" {
		// A durable turn ID is authoritative. If the event is stale and an
		// accepted successor exists, preserve that successor while settling
		// the predecessor; otherwise close only the captured turn so a late
		// completion cannot sweep an unrelated active turn.
		stale := s.streamEventIsStalePrompt(payload)
		successorTurnID := s.acceptedDispatchSuccessorTurn(payload.SessionID)
		if successorTurnID != "" && successorTurnID != capturedTurnID {
			stale = true
		}
		if stale && s.acceptedDispatchInFlight(payload.SessionID) {
			s.completeTurnForTaskSessionWithSuccessorPolicy(ctx, payload.TaskID, payload.SessionID, true)
			return
		}
		fixedResourceKey := s.fixedResourceForCleanStreamCompletion(ctx, payload, capturedTurnID)
		if err := s.completeTurnForTaskSessionCheckedOwned(ctx, payload.TaskID, payload.SessionID, capturedTurnID); err != nil {
			s.logger.Warn("failed to complete stream event's captured turn",
				zap.String("session_id", payload.SessionID),
				zap.String("turn_id", capturedTurnID),
				zap.Error(err))
		} else {
			s.profileExecutionResolver.ResetFixedProfileCircuitFailures(ctx, fixedResourceKey)
		}
		if successorTurnID == capturedTurnID {
			s.clearAcceptedQueuedDispatch(payload.SessionID)
		}
		return
	}
	s.completeTurnForTaskSessionWithSuccessorPolicy(
		ctx,
		payload.TaskID,
		payload.SessionID,
		s.streamEventIsStalePrompt(payload),
	)
}

// handleAgentErrorEvent handles agentEventError events by creating an error message and completing the turn.

func (s *Service) verifyExpectedTurnOwnership(ctx context.Context, sessionID, expectedTurnID string) error {
	if s.turnService == nil || expectedTurnID == "" {
		return nil
	}
	turn, err := s.turnService.GetActiveTurn(ctx, sessionID)
	if err != nil {
		if isNoActiveTurnError(err) {
			return nil
		}
		return fmt.Errorf("look up captured active turn: %w", err)
	}
	if turn != nil && turn.ID != expectedTurnID {
		return fmt.Errorf("captured cancelled turn %s was superseded by active turn %s", expectedTurnID, turn.ID)
	}
	return nil
}
