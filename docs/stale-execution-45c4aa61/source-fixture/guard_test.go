package fixture
import("context";"errors";"testing")
type turn struct{ID string}
type turns struct{current *turn;err error}
func(t *turns)GetActiveTurn(context.Context,string)(*turn,error){return t.current,t.err}
type eventData struct{PromptGeneration uint64}
type AgentStreamEventPayload struct{TaskID,SessionID,ExecutionID,AgentID string;Data *eventData}
type resetter struct{}
func(*resetter)ResetFixedProfileCircuitFailures(context.Context,string){}
type fakeLogger struct{s *Service}
func(l *fakeLogger)Warn(string,...any){l.s.warnings++}
var zap=struct{String func(string,string)any;Error func(error)any}{func(string,string)any{return nil},func(error)any{return nil}}
type manager struct{owns bool}
func(m manager)OwnsPromptGeneration(string,string,uint64)bool{return m.owns}
type Service struct{turnService *turns;agentManager any;profileExecutionResolver *resetter;logger *fakeLogger;successor string;inflight bool;closed,warnings,preserved int}
func(s *Service)reconcileCIAutoFixTurnBeforeCompletion(context.Context,string,string,string){}
func(s *Service)acceptedDispatchSuccessorTurn(string)string{return s.successor}
func(s *Service)acceptedDispatchInFlight(string)bool{return s.inflight}
func(s *Service)fixedResourceForCleanStreamCompletion(context.Context,*AgentStreamEventPayload,string)string{return "synthetic"}
func(s *Service)completeTurnForTaskSessionCheckedOwned(c context.Context,task,session,captured string)error{if err:=s.verifyExpectedTurnOwnership(c,session,captured);err!=nil{return err};if s.turnService.current!=nil{s.closed++;s.turnService.current=nil};return nil}
func(s *Service)completeTurnForTaskSessionWithSuccessorPolicy(_ context.Context,_,_ string,preserve bool){if preserve{s.preserved++}}
func isNoActiveTurnError(error)bool{return false}
func makeService()*Service{s:=&Service{turnService:&turns{current:&turn{ID:"wakeup"}},agentManager:manager{true},profileExecutionResolver:&resetter{}};s.logger=&fakeLogger{s};return s}
func payload()*AgentStreamEventPayload{return &AgentStreamEventPayload{TaskID:"synthetic-task",SessionID:"synthetic-session",ExecutionID:"synthetic-execution",Data:&eventData{1}}}
func TestCapturedPredecessorCannotSettleWakeup(t *testing.T){s:=makeService();s.completeTurnForStreamEvent(context.Background(),payload(),"predecessor");if s.closed!=0||s.warnings!=1||s.turnService.current.ID!="wakeup"{t.Fatal("successor guard changed")}}
func TestCorrectWakeupCaptureSettlesExactTurn(t *testing.T){s:=makeService();s.completeTurnForStreamEvent(context.Background(),payload(),"wakeup");if s.closed!=1||s.warnings!=0{t.Fatal("exact capture not settled")}}
func TestAcceptedSuccessorRemainsProtected(t *testing.T){s:=makeService();s.successor="wakeup";s.inflight=true;s.completeTurnForStreamEvent(context.Background(),payload(),"predecessor");if s.closed!=0||s.preserved!=1{t.Fatal("accepted successor must survive")}}
func TestLookupUncertaintyDoesNotSettle(t *testing.T){s:=makeService();s.turnService.err=errors.New("synthetic lookup unavailable");s.completeTurnForStreamEvent(context.Background(),payload(),"wakeup");if s.closed!=0||s.warnings!=1{t.Fatal("uncertainty not preserved")}}
func TestStaleGenerationWithoutAcceptedSuccessorStillCannotSweep(t *testing.T){s:=makeService();s.agentManager=manager{false};s.completeTurnForStreamEvent(context.Background(),payload(),"predecessor");if s.closed!=0||s.warnings!=1{t.Fatal("stale event swept successor")}}
func TestNoActiveTurnIsHarmless(t *testing.T){s:=makeService();s.turnService.current=nil;s.completeTurnForStreamEvent(context.Background(),payload(),"predecessor");if s.closed!=0||s.warnings!=0{t.Fatal("idle event changed state")}}
func(s *Service)clearAcceptedQueuedDispatch(string){s.successor="";s.inflight=false}
