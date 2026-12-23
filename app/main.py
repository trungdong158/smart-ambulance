"""Smart Ambulance - MVP tái cấu trúc. Dữ liệu xe/cơ sở mẫu chỉ dùng trình diễn."""
import os, sqlite3, time, hmac, json
from pathlib import Path
from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect, Header
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator
from .graph import load
from .world import make_world

BASE=Path(__file__).resolve().parent.parent
DB_PATH=Path(os.getenv('SMART_AMBULANCE_DB',BASE/'data'/'smart_ambulance.db'))
DB_PATH.parent.mkdir(parents=True,exist_ok=True)
DEMO_MODE=os.getenv('SMART_AMBULANCE_DEMO','1')=='1'
# Mật khẩu mặc định chỉ dành cho chạy thử trên máy cá nhân; phải đổi trước khi triển khai.
ADMIN_PASSWORD=os.getenv('SMART_AMBULANCE_ADMIN_PASSWORD','demo-admin-123')
DRIVER_PASSWORD=os.getenv('SMART_AMBULANCE_DRIVER_PASSWORD','demo-driver-123')
g=load(cache=str(BASE/'data'/'graph.pkl')); ambs,hosps=make_world(g)
CENTER=[sum(v[0] for v in g.nodes.values())/len(g.nodes),sum(v[1] for v in g.nodes.values())/len(g.nodes)]
clients=set()
from contextlib import contextmanager
@contextmanager
def db():
 c=sqlite3.connect(DB_PATH, timeout=15)
 c.row_factory=sqlite3.Row
 try:
  c.execute('PRAGMA foreign_keys=ON')
  yield c
  c.commit()
 except Exception:
  c.rollback()
  raise
 finally:
  c.close()

def require_staff(role: str, supplied_role: str, supplied_password: str):
 expected = ADMIN_PASSWORD if role == 'dispatcher' else DRIVER_PASSWORD
 if supplied_role != role or not hmac.compare_digest(supplied_password or '', expected):
  raise HTTPException(401, 'Thông tin đăng nhập nhân viên không chính xác.')
def init_db():
 with db() as c:
  c.execute('''CREATE TABLE IF NOT EXISTS cases(id INTEGER PRIMARY KEY AUTOINCREMENT,created_at REAL NOT NULL,updated_at REAL NOT NULL,lat REAL NOT NULL,lon REAL NOT NULL,type TEXT NOT NULL,severity INTEGER NOT NULL,description TEXT NOT NULL,stage TEXT NOT NULL,ambulance_id TEXT,hospital_id INTEGER,eta REAL)''')
  c.execute('''CREATE TABLE IF NOT EXISTS audit_log(id INTEGER PRIMARY KEY AUTOINCREMENT,case_id INTEGER NOT NULL,created_at REAL NOT NULL,action TEXT NOT NULL,note TEXT NOT NULL DEFAULT '')''')
  cols={r['name'] for r in c.execute('PRAGMA table_info(cases)').fetchall()}
  if 'route_to_patient' not in cols: c.execute('ALTER TABLE cases ADD COLUMN route_to_patient TEXT')
  if 'route_to_hospital' not in cols: c.execute('ALTER TABLE cases ADD COLUMN route_to_hospital TEXT')
init_db()
# Khôi phục trạng thái xe/giường từ các ca đang xử lý sau khi máy chủ khởi động lại.
with db() as _con:
    _active = _con.execute("SELECT id,ambulance_id,hospital_id FROM cases WHERE stage IN ('assigned','accepted','en_route','arrived','transporting')").fetchall()
for _r in _active:
    _a=next((x for x in ambs if x['id']==_r['ambulance_id']),None)
    if _a: _a.update(status='busy',case=_r['id'])
    if _r['hospital_id'] is not None and 0 <= _r['hospital_id'] < len(hosps):
        hosps[_r['hospital_id']]['beds']=max(0,hosps[_r['hospital_id']]['beds']-1)
class StaffLogin(BaseModel):
 role:str
 password:str
class NewCase(BaseModel):
 lat:float=Field(ge=-90,le=90); lon:float=Field(ge=-180,le=180); description:str=Field(min_length=3,max_length=2000)
 @field_validator('description')
 @classmethod
 def clean_description(cls, value):
  value=value.strip()
  if len(value)<3: raise ValueError('Vui lòng mô tả tình trạng cần hỗ trợ (ít nhất 3 ký tự).')
  return value
class Dispatch(BaseModel): ambulance_id:str; hospital_id:int
class Status(BaseModel): stage:str
def log(c,cid,action,note=''): c.execute('INSERT INTO audit_log(case_id,created_at,action,note) VALUES(?,?,?,?)',(cid,time.time(),action,note))
def decode_case(r):
 item=dict(r)
 for key in ('route_to_patient','route_to_hospital'):
  try: item[key]=json.loads(item[key]) if item.get(key) else []
  except (TypeError,ValueError): item[key]=[]
 return item
def get_case(cid):
 with db() as c: r=c.execute('SELECT * FROM cases WHERE id=?',(cid,)).fetchone()
 if not r: raise HTTPException(404,'Không tìm thấy yêu cầu')
 return decode_case(r)
def snapshot():
 with db() as c: rows=c.execute('SELECT * FROM cases ORDER BY id DESC LIMIT 200').fetchall()
 return {'mode':'demo' if DEMO_MODE else 'configured','notice':'Xe và cơ sở y tế hiện là dữ liệu trình diễn; chưa kết nối tổng đài 115 hay đơn vị vận hành thực tế.','center':CENTER,'ambs':[{'id':a['id'],'lat':a['pos'][0],'lon':a['pos'][1],'status':a['status'],'case':a['case'],'home':hosps[a['home']]['name']} for a in ambs],'hosps':[{'id':h['id'],'name':h['name'],'specialties':h['sp'],'beds_demo':h['beds'],'lat':g.nodes[h['node']][0],'lon':g.nodes[h['node']][1]} for h in hosps],'cases':[decode_case(r) for r in rows]}
async def broadcast():
 data=snapshot()
 for w in list(clients):
  try: await w.send_json(data)
  except Exception: clients.discard(w)
@asynccontextmanager
async def lifespan(app): yield
app=FastAPI(title='Smart Ambulance',version='2.1.0',lifespan=lifespan)
@app.get('/api/health')
def health(): return {'status':'ok','service':'Smart Ambulance','version':'2.1.0','database':'sqlite','demo_mode':DEMO_MODE,'staff_authentication':True,'road_nodes':len(g.nodes),'road_edges':sum(map(len,g.adj.values())),'road_source':getattr(g,'source','cached_or_unknown')}
@app.get('/api/state')
def state(): return snapshot()
@app.post('/api/staff/login')
def staff_login(b:StaffLogin):
 expected = ADMIN_PASSWORD if b.role == 'dispatcher' else DRIVER_PASSWORD if b.role == 'driver' else None
 if expected is None or not hmac.compare_digest(b.password or '', expected):
  raise HTTPException(401, 'Mật khẩu hoặc vai trò không chính xác.')
 return {'ok':True,'role':b.role}
@app.post('/api/cases',status_code=201)
async def create_case(b:NewCase):
 now=time.time()
 with db() as c:
  cur=c.execute("INSERT INTO cases(created_at,updated_at,lat,lon,type,severity,description,stage) VALUES(?,?,?,?,?,?,?,'pending')",(now,now,b.lat,b.lon,'Chưa phân loại',0,b.description.strip()))
  cid=cur.lastrowid; log(c,cid,'created','Người dùng gửi yêu cầu hỗ trợ qua giao diện web.')
 await broadcast(); return get_case(cid)
@app.get('/api/cases/{cid}')
def detail(cid:int):
 item=get_case(cid)
 with db() as c: item['history']=[dict(r) for r in c.execute('SELECT created_at,action,note FROM audit_log WHERE case_id=? ORDER BY id',(cid,))]
 return item
@app.post('/api/cases/{cid}/dispatch')
async def dispatch(cid:int,b:Dispatch,x_staff_role:str=Header(default=''),x_staff_password:str=Header(default='')):
 require_staff('dispatcher',x_staff_role,x_staff_password)
 if not DEMO_MODE: raise HTTPException(409,'Chưa cấu hình kết nối điều phối thực tế.')
 a=next((x for x in ambs if x['id']==b.ambulance_id),None)
 if not a: raise HTTPException(404,'Không tìm thấy xe')
 if not 0<=b.hospital_id<len(hosps): raise HTTPException(404,'Không tìm thấy cơ sở')
 h=hosps[b.hospital_id]
 with db() as c:
  r=c.execute('SELECT * FROM cases WHERE id=?',(cid,)).fetchone()
  if not r: raise HTTPException(404,'Không tìm thấy yêu cầu')
  if r['stage']!='pending': raise HTTPException(409,'Yêu cầu không còn ở trạng thái chờ')
  if a['status']!='free': raise HTTPException(409,'Xe không sẵn sàng')
  if h['beds']<=0: raise HTTPException(409,'Cơ sở demo hết giường mẫu')
  node=g.nearest(r['lat'],r['lon']); d,prev=g.dijkstra(a['node'],[node]); eta=round(d.get(node,0)/60,1)
  path_patient=g.path(prev,a['node'],node)
  _,prev_hospital=g.dijkstra(node,[h['node']])
  path_hospital=g.path(prev_hospital,node,h['node'])
  route_patient=[[g.nodes[n][0],g.nodes[n][1]] for n in path_patient]
  route_hospital=[[g.nodes[n][0],g.nodes[n][1]] for n in path_hospital]
  c.execute("UPDATE cases SET updated_at=?,stage='assigned',ambulance_id=?,hospital_id=?,eta=?,route_to_patient=?,route_to_hospital=? WHERE id=?",(time.time(),a['id'],h['id'],eta,json.dumps(route_patient),json.dumps(route_hospital),cid))
  log(c,cid,'assigned',f"Phân công xe {a['id']} và cơ sở {h['name']} (dữ liệu demo).")
  a.update(status='busy',case=cid); h['beds']-=1
 await broadcast(); return get_case(cid)
@app.post('/api/cases/{cid}/status')
async def update_status(cid:int,b:Status,x_staff_role:str=Header(default=''),x_staff_password:str=Header(default='')):
 require_staff('driver',x_staff_role,x_staff_password)
 transitions={'assigned':{'accepted','cancelled'},'accepted':{'en_route','cancelled'},'en_route':{'arrived','cancelled'},'arrived':{'transporting','completed'},'transporting':{'completed'},'pending':{'cancelled'}}
 with db() as c:
  r=c.execute('SELECT * FROM cases WHERE id=?',(cid,)).fetchone()
  if not r: raise HTTPException(404,'Không tìm thấy yêu cầu')
  if b.stage not in transitions.get(r['stage'],set()): raise HTTPException(409,f"Không thể chuyển từ {r['stage']} sang {b.stage}")
  c.execute('UPDATE cases SET stage=?,updated_at=? WHERE id=?',(b.stage,time.time(),cid)); log(c,cid,b.stage,'Cập nhật trạng thái.')
  if b.stage in ('completed','cancelled') and r['ambulance_id']:
   a=next((x for x in ambs if x['id']==r['ambulance_id']),None)
   if a: a.update(status='free',case=None)
   if r['hospital_id'] is not None: hosps[r['hospital_id']]['beds']+=1
 await broadcast(); return get_case(cid)
@app.websocket('/ws')
async def ws(w:WebSocket):
 await w.accept(); clients.add(w)
 try:
  await w.send_json(snapshot())
  while True: await w.receive_text()
 except WebSocketDisconnect: clients.discard(w)
app.mount('/',StaticFiles(directory=str(BASE/'static'),html=True),name='ui')
