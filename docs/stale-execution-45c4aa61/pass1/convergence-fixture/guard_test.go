package fixture
import("context";"errors";"testing")
const starting="STARTING";const running="RUNNING"
type Session struct{ID,State,AgentExecutionID string}
type Terminal struct{ExecutionID string}
type manager interface{GetExecutionIDForSession(context.Context,string)(string,error);IsAgentReadyForPrompt(context.Context,string)bool}
type native struct{id string;ready bool;err error}
func(n native)GetExecutionIDForSession(context.Context,string)(string,error){return n.id,n.err}
func(n native)IsAgentReadyForPrompt(context.Context,string)bool{return n.ready}
type Service struct{agentManager manager;turn string;turnError error;pending bool}
func(s *Service)isInitialTaskBriefDispatchPending(string)bool{return s.pending}
func(s *Service)peekActiveTurnID(context.Context,string)(string,error){return s.turn,s.turnError}
func base()(*Service,*Session){return &Service{agentManager:native{id:"execution",ready:true}},&Session{ID:"session",State:running,AgentExecutionID:"execution"}}
func TestOpenWakeupTurnPreventsExistingConvergence(t *testing.T){s,row:=base();s.turn="open-wakeup";if s.deliverySessionStateRuntimeIdle(context.Background(),row){t.Fatal("open turn ignored")}}
func TestNoOpenTurnAndExactReadyOwnerEligible(t *testing.T){s,row:=base();if !s.deliverySessionStateRuntimeIdle(context.Background(),row){t.Fatal("exact idle owner rejected")}}
func TestForeignOrMissingExecutionRefused(t *testing.T){for _,id:=range []string{"foreign",""}{s,row:=base();s.agentManager=native{id:id,ready:true};if s.deliverySessionStateRuntimeIdle(context.Background(),row){t.Fatal("foreign owner admitted")}}}
func TestPendingInitialDispatchRefused(t *testing.T){s,row:=base();s.pending=true;if s.deliverySessionStateRuntimeIdle(context.Background(),row){t.Fatal("pending dispatch ignored")}}
func TestUnavailableNativeOrTurnStateRefused(t *testing.T){for _,kind:=range []string{"native","turn"}{s,row:=base();if kind=="native"{s.agentManager=native{id:"execution",ready:true,err:errors.New("synthetic")}}else{s.turnError=errors.New("synthetic")};if s.deliverySessionStateRuntimeIdle(context.Background(),row){t.Fatal("uncertainty ignored")}}}
func TestNotReadyRefused(t *testing.T){s,row:=base();s.agentManager=native{id:"execution",ready:false};if s.deliverySessionStateRuntimeIdle(context.Background(),row){t.Fatal("not-ready admitted")}}
func TestCandidateStateAndExecutionRemainBound(t *testing.T){_,row:=base();if !deliverySessionStateCandidate(row,&Terminal{ExecutionID:"execution"}){t.Fatal("bound candidate rejected")};if deliverySessionStateCandidate(row,&Terminal{ExecutionID:"foreign"}){t.Fatal("foreign terminal admitted")};row.State="WAITING_FOR_INPUT";if deliverySessionStateCandidate(row,&Terminal{}){t.Fatal("settled row rewritten")}}
