package proof
import("context";"database/sql";"reflect";"time")
const DeliveryEffectCompleted="completed"
type AgentDeliveryEffect struct {EffectKey,StreamID,EffectType,State,SessionID,IncarnationID,SubmissionID,TurnID,Outcome string;Sequence,HarnessGeneration int64}
type DB struct{};func(DB)Rebind(s string)string{return s}
type Repository struct{db DB}
type Tx struct{effect *AgentDeliveryEffect;completed bool;err error;queries int}
type Row struct{tx *Tx}
func(t *Tx)QueryRowxContext(_ context.Context,_ string,args ...any)Row{t.queries++;if len(args)!=1||t.effect==nil||args[0]!=t.effect.EffectKey {return Row{&Tx{err:sql.ErrNoRows}}};return Row{t}}
func(r Row)Scan(dst ...any)error{t:=r.tx;if t.err!=nil{return t.err};e:=t.effect;v:=[]any{e.EffectKey,e.StreamID,e.Sequence,e.EffectType,e.State,sql.NullTime{Time:time.Unix(1,0),Valid:t.completed},e.SessionID,e.IncarnationID,e.HarnessGeneration,e.SubmissionID,e.TurnID,e.Outcome};for i,x:=range v{reflect.ValueOf(dst[i]).Elem().Set(reflect.ValueOf(x))};return nil}
type TaskSession struct{ID,TaskID string}
type AgentDeliveryRecovery struct{IncarnationID,SubmissionID string;HarnessGeneration,Revision int64}
type SessionDeliveryRecoveryIdentity struct{}
type SessionRecoveryBlock struct{ConsumerReference,DeliverySubmissionID string}
type sessionRecoveryBlockStore interface{GetOpenSessionRecoveryBlock(context.Context,string,string,int64)(*SessionRecoveryBlock,error)}
type blockStore struct{block *SessionRecoveryBlock;err error}
func(b blockStore)GetOpenSessionRecoveryBlock(context.Context,string,string,int64)(*SessionRecoveryBlock,error){return b.block,b.err}
type SessionDeliveryRecoveryResponse struct{Outcome,Reason string}
const SessionDeliveryRecoveryBlocked="blocked";const SessionDeliveryRecoverySettled="settled";const agentDeliveryConsumer="agent_delivery"
func sessionDeliveryRecoveryResponse(_,_,outcome,reason string,_ int64,_ *SessionDeliveryRecoveryIdentity)*SessionDeliveryRecoveryResponse{return &SessionDeliveryRecoveryResponse{outcome,reason}}
type Service struct{repo any;settlementErr error;reconcileCalls int;fullySettled,openWakeup bool}
func(s *Service)reconcileAgentDeliverySettlements(context.Context,string)error{s.reconcileCalls++;return s.settlementErr}
