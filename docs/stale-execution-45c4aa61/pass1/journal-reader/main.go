// Support-only exact-owner read-only observation; no service/agent API.
package main

import (
 "bytes"
 "crypto/sha256"
 "encoding/binary"
 "encoding/hex"
 "encoding/json"
 "errors"
 "fmt"
 "io"
 "os"
 "path/filepath"
 "strconv"
 "strings"
 "syscall"
 "time"

 bolt "go.etcd.io/bbolt"
 "golang.org/x/sys/unix"
)
const session = "713ffaf0-0a21-41bc-a3f6-6bfd023b102c"
const incarnation = "c7e81a06-157e-4ec6-a169-11e92c223eb1"
const streamID = incarnation+":g2"
const submissionID = "prompt:internal:4c07f7a7-319c-4b06-bcb4-48fe9f749cba"
const journalPath = "/data/agentctl-journals/"+session+"/delivery.bbolt"
const maxJournal = 8<<20

type Submission struct {
 ID string `json:"id"`;SessionID string `json:"session_id"`;IncarnationID string `json:"incarnation_id"`
 HarnessGeneration uint64 `json:"harness_generation"`;StreamID string `json:"stream_id"`;State string `json:"state"`
 TerminalEventRetained bool `json:"terminal_event_retained"`;TerminalSequence uint64 `json:"terminal_sequence"`;Retired bool `json:"retired"`
 CreatedAt time.Time `json:"created_at"`;UpdatedAt time.Time `json:"updated_at"`
}
type Stream struct {
 SessionID string `json:"session_id"`;IncarnationID string `json:"incarnation_id"`;HarnessGeneration uint64 `json:"harness_generation"`;StreamID string `json:"stream_id"`
 HighWater uint64 `json:"high_water"`;Acknowledged uint64 `json:"acknowledged"`;FirstRetained uint64 `json:"first_retained"`;Sealed bool `json:"sealed"`
}
type Event struct {
 SessionID string `json:"session_id"`;IncarnationID string `json:"incarnation_id"`;HarnessGeneration uint64 `json:"harness_generation"`;StreamID string `json:"stream_id"`
 Sequence uint64 `json:"sequence"`;SubmissionID string `json:"submission_id"`;Type string `json:"type"`;Terminal bool `json:"terminal"`;CreatedAt time.Time `json:"created_at"`
}
type Projection struct {
 ObservedAt time.Time `json:"observed_at"`;SnapshotSHA256 string `json:"snapshot_sha256"`;SourceBytes int64 `json:"source_bytes"`;SourceStable bool `json:"source_stable"`
 JournalVersion uint32 `json:"journal_version"`;ReadTransaction uint64 `json:"read_transaction"`
 SelectedSubmission *Submission `json:"selected_submission"`;CurrentStream *Stream `json:"current_stream"`;Tail []Event `json:"current_stream_event_tail"`
 SubmissionCounts map[string]int `json:"same_session_submission_state_counts"`;UnresolvedCount int `json:"same_session_unresolved_count"`
 SourceWrites int `json:"source_writes"`;CredentialReads int `json:"credential_reads"`;PayloadFieldsExported int `json:"payload_fields_exported"`
}
func unresolved(s Submission)bool {
 if s.Retired && (s.State=="interrupted_unknown" || s.State=="completed"&&!s.TerminalEventRetained){return false}
 switch s.State {case "prepared","accepted","dispatching","interrupted_unknown":return true;case "completed":return !s.TerminalEventRetained};return false
}
func inspect(db *bolt.DB)(Projection,error){
 out:=Projection{SubmissionCounts:map[string]int{},Tail:[]Event{}}
 err:=db.View(func(tx *bolt.Tx)error{
  for range tx.Check(){return errors.New("snapshot-structure-invalid")}
  meta:=tx.Bucket([]byte("meta"));subs:=tx.Bucket([]byte("submissions"));streams:=tx.Bucket([]byte("stream_meta"));events:=tx.Bucket([]byte("events"))
  if meta==nil||subs==nil||streams==nil||events==nil{return errors.New("journal-schema-missing")}
  v:=meta.Get([]byte("version"));if len(v)!=4||binary.BigEndian.Uint32(v)!=2{return errors.New("journal-version-unsupported")};out.JournalVersion=2;out.ReadTransaction=uint64(tx.ID())
  count:=0
  if err:=subs.ForEach(func(_,raw []byte)error{
   count++;if count>10000||raw==nil{return errors.New("submission-bound-or-schema")}
   var s Submission;if json.Unmarshal(raw,&s)!=nil{return errors.New("submission-schema")}
   if s.SessionID!=session{return errors.New("foreign-submission-owner")}
   switch s.State{case "prepared","accepted","dispatching","completed","failed","cancelled","interrupted_unknown":default:return errors.New("unknown-submission-state")}
   out.SubmissionCounts[s.State]++;if unresolved(s){out.UnresolvedCount++}
   if s.ID==submissionID{if s.IncarnationID!=incarnation||s.HarnessGeneration!=2||s.StreamID!=streamID{return errors.New("selected-submission-binding")};copy:=s;out.SelectedSubmission=&copy}
   return nil
  });err!=nil{return err}
  raw:=streams.Get([]byte(streamID));if raw==nil{return errors.New("current-stream-missing")}
  var s Stream;if json.Unmarshal(raw,&s)!=nil||s.SessionID!=session||s.IncarnationID!=incarnation||s.HarnessGeneration!=2||s.StreamID!=streamID{return errors.New("current-stream-binding")};out.CurrentStream=&s
  b:=events.Bucket([]byte(streamID));if b==nil{return errors.New("current-events-missing")};c:=b.Cursor()
  for k,v:=c.Last();k!=nil&&len(out.Tail)<3;k,v=c.Prev(){
   var e Event;if len(k)!=8||json.Unmarshal(v,&e)!=nil||e.Sequence!=binary.BigEndian.Uint64(k)||e.SessionID!=session||e.IncarnationID!=incarnation||e.HarnessGeneration!=2||e.StreamID!=streamID{return errors.New("event-binding")}
   // Only a fixed event-kind vocabulary may leave the journal.
   switch e.Type{case "complete","message","thinking","tool_call","tool_result","tool_call_update","permission_request","error","session_status","status","output","usage","available_commands_update","current_mode_update","config_option_update","plan":default:e.Type="other-not-exported"}
   if e.SubmissionID!=submissionID&&e.SubmissionID!=""{e.SubmissionID="other-same-session-not-exported"};out.Tail=append(out.Tail,e)
  }
  return nil
 });return out,err
}
type stamp struct{Dev,Ino,Size uint64;Mtime,Ctime unix.Timespec}
func fstamp(f *os.File)(stamp,error){var s unix.Stat_t;if err:=unix.Fstat(int(f.Fd()),&s);err!=nil{return stamp{},err};if s.Mode&unix.S_IFMT!=unix.S_IFREG||s.Uid!=1000||s.Nlink!=1||s.Mode&0022!=0||s.Size<=0||s.Size>maxJournal{return stamp{},errors.New("source-custody-or-bound")};return stamp{uint64(s.Dev),s.Ino,uint64(s.Size),s.Mtim,s.Ctim},nil}
func snapshot(f *os.File,afterCopy func())(*os.File,string,error){
 before,err:=fstamp(f);if err!=nil{return nil,"",err}
 head:=make([]byte,min(65536,int(before.Size)));if _,err=io.ReadFull(io.NewSectionReader(f,0,int64(before.Size)),head);err!=nil{return nil,"",errors.New("source-header-short")}
 fd,err:=unix.MemfdCreate("support-exact-journal",unix.MFD_CLOEXEC|unix.MFD_ALLOW_SEALING);if err!=nil{return nil,"",errors.New("anonymous-snapshot-unavailable")};m:=os.NewFile(uintptr(fd),"anonymous-support-snapshot");ok:=false;defer func(){if !ok{m.Close()}}()
 digest:=sha256.New();if _,err=io.CopyN(io.MultiWriter(m,digest),io.NewSectionReader(f,0,int64(before.Size)),int64(before.Size));err!=nil{return nil,"",errors.New("source-copy-failed")}
 if afterCopy!=nil{afterCopy()}
 after,err:=fstamp(f);if err!=nil||before!=after{return nil,"",errors.New("source-changed-during-observation")}
 check:=make([]byte,len(head));if _,err=f.ReadAt(check,0);err!=nil||!bytes.Equal(head,check){return nil,"",errors.New("source-header-changed")}
 if _,err=unix.FcntlInt(m.Fd(),unix.F_ADD_SEALS,unix.F_SEAL_WRITE|unix.F_SEAL_GROW|unix.F_SEAL_SHRINK|unix.F_SEAL_SEAL);err!=nil{return nil,"",errors.New("snapshot-not-sealed")}
 ok=true;return m,hex.EncodeToString(digest.Sum(nil)),nil
}
func verifyController()error{
 raw,err:=os.ReadFile("/proc/359/stat");if err!=nil{return errors.New("controller-unavailable")};s:=strings.Fields(string(raw)[strings.LastIndex(string(raw),")")+2:]);if len(s)<20||s[19]!="175394246"{return errors.New("controller-birth-changed")}
 target,err:=os.Stat("/proc/359/fd/296");if err!=nil{return errors.New("controller-journal-unavailable")};source,err:=os.Stat(journalPath);if err!=nil||!os.SameFile(target,source){return errors.New("controller-journal-binding-changed")};return nil
}
func live()(Projection,error){
 if os.Getuid()!=1000{return Projection{},errors.New("support-reader-uid-mismatch")};if err:=verifyController();err!=nil{return Projection{},err}
 owner,err:=os.ReadFile(filepath.Join(filepath.Dir(journalPath),".owner"));if err!=nil||strings.TrimSpace(string(owner))!=session{return Projection{},errors.New("journal-owner-marker-mismatch")}
 fd,err:=unix.Open(journalPath,unix.O_RDONLY|unix.O_NOFOLLOW|unix.O_CLOEXEC,0);if err!=nil{return Projection{},errors.New("source-open-failed")};f:=os.NewFile(uintptr(fd),"exact-owner-source");defer f.Close()
 before,err:=fstamp(f);if err!=nil{return Projection{},err};m,hash,err:=snapshot(f,nil);if err!=nil{return Projection{},err};defer m.Close()
 db,err:=bolt.Open("/proc/self/fd/"+strconv.Itoa(int(m.Fd())),0400,&bolt.Options{ReadOnly:true,Timeout:100*time.Millisecond});if err!=nil{return Projection{},errors.New("snapshot-open-failed")};defer db.Close()
 out,err:=inspect(db);if err!=nil{return Projection{},err};after,err:=fstamp(f);if err!=nil||before!=after{return Projection{},errors.New("source-changed-during-observation")};if err:=verifyController();err!=nil{return Projection{},err}
 out.ObservedAt=time.Now().UTC();out.SnapshotSHA256=hash;out.SourceBytes=int64(before.Size);out.SourceStable=true;return out,nil
}
func main(){
 if len(os.Args)!=2||os.Args[1]!="--exact-read-only"{fmt.Fprintln(os.Stderr,"fixed-read-only-mode-required");os.Exit(2)}
 out,err:=live();if err!=nil{_ = json.NewEncoder(os.Stdout).Encode(map[string]any{"observed":false,"error_category":err.Error(),"source_writes":0});return};_ = json.NewEncoder(os.Stdout).Encode(out)
}
var _ = syscall.O_RDONLY
