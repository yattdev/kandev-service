package main
import("testing";"path/filepath";"encoding/json";"encoding/binary";"os";"bytes";"crypto/sha256";"time";bolt "go.etcd.io/bbolt";"golang.org/x/sys/unix")
func fixture(t *testing.T, mutate func(map[string]any,map[string]any,map[string]any)) string {
 t.Helper();p:=filepath.Join(t.TempDir(),"fixture.bbolt");db,e:=bolt.Open(p,0600,nil);if e!=nil{t.Fatal(e)}
 e=db.Update(func(tx *bolt.Tx)error{
  m,_:=tx.CreateBucket([]byte("meta"));v:=make([]byte,4);binary.BigEndian.PutUint32(v,2);m.Put([]byte("version"),v)
  s,_:=tx.CreateBucket([]byte("submissions"));streams,_:=tx.CreateBucket([]byte("stream_meta"));events,_:=tx.CreateBucket([]byte("events"));b,_:=events.CreateBucket([]byte(streamID))
  sub:=map[string]any{"id":submissionID,"session_id":session,"incarnation_id":incarnation,"harness_generation":2,"stream_id":streamID,"state":"completed","terminal_event_retained":true,"terminal_sequence":1,"payload":"private-synthetic-prompt"}
  stream:=map[string]any{"session_id":session,"incarnation_id":incarnation,"harness_generation":2,"stream_id":streamID,"high_water":1,"acknowledged":1,"first_retained":1}
  ev:=map[string]any{"session_id":session,"incarnation_id":incarnation,"harness_generation":2,"stream_id":streamID,"sequence":1,"submission_id":submissionID,"type":"complete","terminal":true,"payload":"private-synthetic-output"}
  if mutate!=nil{mutate(sub,stream,ev)}
  enc:=func(x any)[]byte{b,e:=json.Marshal(x);if e!=nil{t.Fatal(e)};return b};s.Put([]byte(submissionID),enc(sub));streams.Put([]byte(streamID),enc(stream));k:=make([]byte,8);binary.BigEndian.PutUint64(k,1);b.Put(k,enc(ev));return nil
 });if e!=nil{t.Fatal(e)};if e=db.Close();e!=nil{t.Fatal(e)};return p
}
func readFixture(t *testing.T,p string)(Projection,error){t.Helper();db,e:=bolt.Open(p,0400,&bolt.Options{ReadOnly:true,Timeout:100*time.Millisecond});if e!=nil{t.Fatal(e)};defer db.Close();return inspect(db)}
func TestCompletedProjectionDoesNotExportPayload(t *testing.T){p:=fixture(t,nil);before,_:=os.ReadFile(p);out,e:=readFixture(t,p);if e!=nil{t.Fatal(e)};if out.SelectedSubmission==nil||out.UnresolvedCount!=0||!out.Tail[0].Terminal{t.Fatal("terminal proof lost")};b,_:=json.Marshal(out);if bytes.Contains(b,[]byte("private-synthetic"))||bytes.Contains(b,[]byte(`"payload"`)){t.Fatal("private field exported")};after,_:=os.ReadFile(p);if !bytes.Equal(before,after){t.Fatal("source changed")}}
func TestForeignSubmissionRefused(t *testing.T){p:=fixture(t,func(s,_,_ map[string]any){s["session_id"]="foreign"});if _,e:=readFixture(t,p);e==nil{t.Fatal("foreign owner admitted")}}
func TestForeignStreamRefused(t *testing.T){p:=fixture(t,func(_,s,_ map[string]any){s["incarnation_id"]="foreign"});if _,e:=readFixture(t,p);e==nil{t.Fatal("foreign stream admitted")}}
func TestForeignEventRefused(t *testing.T){p:=fixture(t,func(_,_,e map[string]any){e["session_id"]="foreign"});if _,e:=readFixture(t,p);e==nil{t.Fatal("foreign event admitted")}}
func TestAcceptedAndUnknownRemainUnresolved(t *testing.T){for _,state:=range []string{"prepared","accepted","dispatching","interrupted_unknown"}{t.Run(state,func(t *testing.T){p:=fixture(t,func(s,_,_ map[string]any){s["state"]=state});out,e:=readFixture(t,p);if e!=nil||out.UnresolvedCount!=1{t.Fatal("unresolved work lost",e)}})}}
func TestCompletedWithoutTerminalUnresolved(t *testing.T){p:=fixture(t,func(s,_,_ map[string]any){s["terminal_event_retained"]=false});out,e:=readFixture(t,p);if e!=nil||out.UnresolvedCount!=1{t.Fatal("unproven terminal accepted",e)}}
func TestUnknownStateRefused(t *testing.T){p:=fixture(t,func(s,_,_ map[string]any){s["state"]="unknown-private-value"});if _,e:=readFixture(t,p);e==nil||e.Error()!="unknown-submission-state"{t.Fatal("unknown state exported",e)}}
func TestSnapshotSealedAndOriginalUnchanged(t *testing.T){p:=fixture(t,nil);before,_:=os.ReadFile(p);f,e:=os.Open(p);if e!=nil{t.Fatal(e)};defer f.Close();m,h,e:=snapshot(f,nil);if e!=nil{t.Fatal(e)};defer m.Close();sum:=sha256.Sum256(before);if h!=fmtHex(sum[:]){t.Fatal("snapshot differs")};if _,e=m.Write([]byte("mutation"));e==nil{t.Fatal("snapshot is writable")};after,_:=os.ReadFile(p);if !bytes.Equal(before,after){t.Fatal("original changed")}}
func fmtHex(b []byte) string {const digits="0123456789abcdef";out:=make([]byte,len(b)*2);for i,v:=range b{out[2*i]=digits[v>>4];out[2*i+1]=digits[v&15]};return string(out)}
func TestConcurrentChangeRefused(t *testing.T){p:=fixture(t,nil);f,e:=os.Open(p);if e!=nil{t.Fatal(e)};defer f.Close();m,_,e:=snapshot(f,func(){w,er:=os.OpenFile(p,os.O_WRONLY,0);if er!=nil{t.Fatal(er)};defer w.Close();w.WriteAt([]byte{1},8192)});if m!=nil{m.Close()};if e==nil{t.Fatal("unstable source admitted")}}
func TestNoFollowRefusesSymlink(t *testing.T){p:=fixture(t,nil);link:=filepath.Join(t.TempDir(),"link");if e:=os.Symlink(p,link);e!=nil{t.Fatal(e)};fd,e:=unix.Open(link,unix.O_RDONLY|unix.O_NOFOLLOW,0);if e==nil{unix.Close(fd);t.Fatal("symlink followed")}}
func TestOrdinaryReadonlyOpenDoesNotOverrideWriterLock(t *testing.T){p:=fixture(t,nil);db,e:=bolt.Open(p,0600,nil);if e!=nil{t.Fatal(e)};defer db.Close();rd,e:=bolt.Open(p,0400,&bolt.Options{ReadOnly:true,Timeout:10*time.Millisecond});if rd!=nil{rd.Close()};if e==nil{t.Fatal("writer lock not honored")}}
