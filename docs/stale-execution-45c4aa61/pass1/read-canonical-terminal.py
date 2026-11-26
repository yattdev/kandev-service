import sqlite3,json,datetime
S='713ffaf0-0a21-41bc-a3f6-6bfd023b102c';T='8096dddf-62d8-4418-b0e2-6be6229942d9';I='c7e81a06-157e-4ec6-a169-11e92c223eb1';STREAM=I+':g2';SUB='prompt:internal:4c07f7a7-319c-4b06-bcb4-48fe9f749cba'
c=sqlite3.connect('file:/data/data/kandev.db?mode=ro',uri=True,timeout=5);c.row_factory=sqlite3.Row;c.execute('PRAGMA query_only=ON');c.execute('BEGIN')
assert c.execute('SELECT workspace_id FROM tasks WHERE id=?',(T,)).fetchone()[0]=='25f53734-5aea-490e-b7ba-d5da6fe821dd'
assert c.execute('SELECT agent_profile_id FROM task_sessions WHERE id=? AND task_id=?',(S,T)).fetchone()[0]=='c06ad00e-0da1-429a-8174-54f97164a289'
r={'observed_at':datetime.datetime.now(datetime.timezone.utc).isoformat()}
known=['id','session_id','incarnation_id','harness_generation','owner_generation','state','outcome','created_at','updated_at','fully_settled_at','terminal_stream_id','terminal_sequence','terminal_turn_id']
available={x[1] for x in c.execute('PRAGMA table_info(agent_delivery_submissions)')};selected=[k for k in known if k in available]
r['canonical_submission_metadata']=[dict(x) for x in c.execute('SELECT '+','.join(selected)+' FROM agent_delivery_submissions WHERE session_id=? AND id IN (?,?)',(S,SUB,SUB.removeprefix('prompt:')))]
r['terminal_effect_metadata']=[dict(x) for x in c.execute('SELECT stream_id,sequence,effect_type,state,session_id,incarnation_id,harness_generation,submission_id,turn_id,outcome,created_at,completed_at FROM agent_delivery_effects WHERE session_id=? AND stream_id=? AND sequence=? LIMIT 8',(S,STREAM,23619))]
r['exact_workflow_outcome_proof']=[dict(x) for x in c.execute('SELECT stream_id,sequence,effect_type,state,session_id,incarnation_id,harness_generation,submission_id,turn_id,outcome,completed_at FROM agent_delivery_effects WHERE effect_key=? AND session_id=? LIMIT 1',('workflow.on_turn_complete:dc06a11e-7895-42c2-8ff1-dcce491b1324',S))]
r['terminal_cursor_metadata']=[dict(x) for x in c.execute('SELECT stream_id,session_id,incarnation_id,harness_generation,received_sequence,projected_sequence,remote_high_water,updated_at FROM agent_delivery_cursors WHERE session_id=? AND stream_id=?',(S,STREAM))]
r['open_turns']=[dict(x) for x in c.execute('SELECT id,started_at,completed_at FROM task_session_turns WHERE task_session_id=? AND task_id=? AND completed_at IS NULL LIMIT 3',(S,T))]
r['exact_queue_metadata']=[dict(x) for x in c.execute('SELECT id,position,queued_at FROM queued_messages WHERE session_id=? AND task_id=? ORDER BY position LIMIT 3',(S,T))]
c.rollback();c.close();print(json.dumps(r,indent=2))
