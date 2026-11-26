package proof
import("context";"database/sql";"errors";"time")
func (r *Repository) hasExactAgentDeliveryWorkflowOutcomeTx(
	ctx context.Context,
	tx *Tx,
	terminal *AgentDeliveryEffect,
) bool {
	if !hasExactAgentDeliveryTerminalIdentity(terminal) {
		return false
	}
	var effect AgentDeliveryEffect
	var completedAt sql.NullTime
	err := tx.QueryRowxContext(ctx, r.db.Rebind(`
		SELECT effect_key, stream_id, sequence, effect_type, state, completed_at,
		       session_id, incarnation_id, harness_generation, submission_id, turn_id, outcome
		FROM agent_delivery_effects WHERE effect_key = ?`),
		"workflow.on_turn_complete:"+terminal.TurnID).Scan(
		&effect.EffectKey, &effect.StreamID, &effect.Sequence, &effect.EffectType,
		&effect.State, &completedAt, &effect.SessionID, &effect.IncarnationID,
		&effect.HarnessGeneration, &effect.SubmissionID, &effect.TurnID, &effect.Outcome)
	if err != nil || !completedAt.Valid || effect.State != DeliveryEffectCompleted ||
		!agentDeliveryWorkflowIdentityMatchesTerminal(&effect, terminal) {
		return false
	}
	switch effect.Outcome {
	case "applied", "no_automatic_transition", "not_required":
		return true
	default:
		return false
	}
}

func agentDeliveryWorkflowIdentityMatchesTerminal(effect, terminal *AgentDeliveryEffect) bool {
	return effect.EffectType == "workflow.on_turn_complete" && effect.StreamID == terminal.StreamID &&
		effect.Sequence == terminal.Sequence && effect.SessionID == terminal.SessionID &&
		effect.IncarnationID == terminal.IncarnationID && effect.HarnessGeneration == terminal.HarnessGeneration &&
		effect.SubmissionID == terminal.SubmissionID && effect.TurnID == terminal.TurnID
}

func hasExactAgentDeliveryTerminalIdentity(effect *AgentDeliveryEffect) bool {
	return effect != nil && effect.TurnID != "" && effect.SubmissionID != "" &&
		effect.StreamID != "" && effect.Sequence > 0 && effect.SessionID != "" &&
		effect.IncarnationID != "" && effect.HarnessGeneration > 0
}

func (s *Service) retryTerminalSessionDelivery(ctx context.Context, session *TaskSession, recovery AgentDeliveryRecovery, identity *SessionDeliveryRecoveryIdentity) (*SessionDeliveryRecoveryResponse, error) {
	blocks := s.repo.(sessionRecoveryBlockStore)
	currentGeneration := recovery.HarnessGeneration
	retryCtx, cancel := context.WithTimeout(context.WithoutCancel(ctx), 30*time.Second)
	defer cancel()
	if err := s.reconcileAgentDeliverySettlements(retryCtx, session.ID); err != nil {
		return sessionDeliveryRecoveryResponse(session.TaskID, session.ID, SessionDeliveryRecoveryBlocked,
			"terminal_settlement_pending", recovery.Revision, identity), nil
	}
	remaining, err := blocks.GetOpenSessionRecoveryBlock(retryCtx, session.ID, recovery.IncarnationID, currentGeneration)
	if err != nil && !errors.Is(err, sql.ErrNoRows) {
		return nil, err
	}
	if remaining != nil && remaining.ConsumerReference == agentDeliveryConsumer &&
		remaining.DeliverySubmissionID == recovery.SubmissionID {
		return sessionDeliveryRecoveryResponse(session.TaskID, session.ID, SessionDeliveryRecoveryBlocked,
			"terminal_settlement_pending", recovery.Revision, identity), nil
	}
	return sessionDeliveryRecoveryResponse(session.TaskID, session.ID, SessionDeliveryRecoverySettled,
		"", recovery.Revision, identity), nil
}
