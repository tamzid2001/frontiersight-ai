/* Rendering only: every trajectory/contact is computed by the Python v2 engine. */
import {createRequestScope} from './request-scope-core.mjs';
const workspaceScope=createRequestScope();
let THREE,OrbitControls,mapQ;let rendererImport;
async function loadRenderer(){rendererImport??=Promise.all([import('three'),import('three/addons/OrbitControls.js')]).then(([three,controls])=>{THREE=three;OrbitControls=controls.OrbitControls;mapQ=new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(1,0,0),-Math.PI/2);});return rendererImport;}
const $=id=>document.getElementById(id), root=$('view-physical');
let sceneData,baseline,simulation,comparison,proposal,computedRevision=-1,revision=0,busy=false,playing=false,time=0,last=0;
let renderer,world,camera,orbit,meshes=new Map(),ghosts=new Map(),paths=new Map(),floor;
const colors=[0x38c6d9,0x8494b8,0xffc15e,0xd49b69,0x788ba8,0xf27979,0x94d0a1];
const clone=x=>structuredClone(x);
function status(message,error=false){$('pi-status').textContent=message;$('pi-status').classList.toggle('error',error);}
async function call(operation,data){const ticket=workspaceScope.capture();const response=await fetch('/api/v2/'+operation,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data),signal:AbortSignal.timeout(30000)});const value=await response.json();if(!workspaceScope.current(ticket))throw Error('Workspace changed; old response discarded.');if(!response.ok)throw Error(value.detail||value.error||'Request failed');return value;}
async function action(work){if(busy)return;busy=true;root.setAttribute('aria-busy','true');root.querySelectorAll('[data-pi-request],#pi-demo,#pi-warehouse-variant,#pi-object,#pi-camera').forEach(b=>b.disabled=true);try{await work();}catch(error){status(error.name==='TimeoutError'?'Request timed out; no automatic retry.':error.message,true);}finally{busy=false;root.removeAttribute('aria-busy');root.querySelectorAll('[data-pi-request],#pi-demo,#pi-warehouse-variant,#pi-object,#pi-camera').forEach(b=>b.disabled=false);$('pi-approve').disabled=!proposal||proposal.missing_parameters.length>0;}}
function selected(){return sceneData?.objects.find(o=>o.id===$('pi-object').value);}
function edit(){clearReview();revision++;computedRevision=-1;$('pi-export-run').disabled=true;proposal=null;$('pi-approve').disabled=true;comparison=null;$('pi-proposal').textContent='';}
function loadEditor(){if(!sceneData)return;const old=$('pi-object').value;$('pi-object').replaceChildren(...sceneData.objects.map(o=>new Option(o.label||o.id,o.id)));if(sceneData.objects.some(o=>o.id===old))$('pi-object').value=old;loadObject();$('pi-source').value=JSON.stringify(sceneData,null,2);$('pi-calibration').textContent=sceneData.calibration.status+' · ENU · SI';}
function loadObject(){const object=selected();if(!object)return;$('pi-position').value=object.pose.position_m.join(', ');$('pi-orientation').value=(object.pose.orientation_wxyz||[1,0,0,0]).join(', ');$('pi-velocity').value=(object.velocity_mps||[0,0,0]).join(', ');$('pi-acceleration').value=(object.acceleration_mps2||[0,0,0]).join(', ');$('pi-profile').value=JSON.stringify(object.physics,null,2);$('pi-geometry').value=JSON.stringify(object.geometry);$('pi-joint').value=object.joint?JSON.stringify(object.joint,null,2):'';$('pi-joint').disabled=!object.joint;$('pi-waypoints').value=object.waypoints?JSON.stringify(object.waypoints,null,2):'';$('pi-parent').textContent=object.parent_id?'Local to '+object.parent_id+' · attachment/joint retained':'World ENU body centre';}
function vector(id,n){const a=$(id).value.split(',').map(Number);if(a.length!==n||!a.every(Number.isFinite))throw Error('Enter '+n+' finite comma-separated numbers');return a;}
function applyFields(){const object=selected();if(!object)throw Error('Load a scene first');const next=clone(object);next.pose={position_m:vector('pi-position',3),orientation_wxyz:vector('pi-orientation',4)};next.velocity_mps=vector('pi-velocity',3);next.acceleration_mps2=vector('pi-acceleration',3);next.physics=JSON.parse($('pi-profile').value);next.physics_provenance='ASSUMPTION';next.provenance='ASSUMPTION';next.geometry=JSON.parse($('pi-geometry').value);if($('pi-waypoints').value.trim())next.waypoints=JSON.parse($('pi-waypoints').value);else delete next.waypoints;if(next.joint)next.joint=JSON.parse($('pi-joint').value);return next;}
async function applyObject(){const ticket=workspaceScope.capture();const next=applyFields(),candidate=clone(sceneData);candidate.objects[candidate.objects.findIndex(o=>o.id===next.id)]=next;const validated=await call('scenes/prepare',{scene:candidate});if(!workspaceScope.current(ticket))return;sceneData=validated.scene;edit();loadEditor();await run();}
async function run(){clearReview();const version=revision;playing=false;$('pi-play').textContent='Play';status('Computing deterministic 3D trajectories…');const result=await call('simulations/run',{scene:clone(sceneData)});if(version!==revision)return;comparison=null;simulation=result;computedRevision=version;$('pi-export-run').disabled=false;time=0;$('pi-time').max=sceneData.duration_s;updateEvidence(result);await loadRenderer();if(version!==revision)return;buildWorld();status('Simulation computed. '+result.events.length+' contact/possible-contact events. No physical actuation.');draw();}
async function demo(name){const ticket=workspaceScope.capture();const result=await call('scenes/demo',{demo:name});if(!workspaceScope.current(ticket))return;sceneData=result.scene;baseline=clone(sceneData);edit();loadEditor();await run();}
function initRenderer(){if(renderer)return;const host=$('pi-viewport');renderer=new THREE.WebGLRenderer({antialias:true,alpha:false});renderer.setPixelRatio(Math.min(devicePixelRatio,2));renderer.setClearColor(0x121c29);host.append(renderer.domElement);renderer.domElement.setAttribute('aria-label','ENU 3D simulation. Object values and events are available in the adjacent table.');world=new THREE.Scene();camera=new THREE.PerspectiveCamera(45,1,.05,2000);camera.position.set(13,10,13);orbit=new OrbitControls(camera,renderer.domElement);orbit.target.set(5,1.5,-4);world.add(new THREE.HemisphereLight(0xffffff,0x576079,2));const light=new THREE.DirectionalLight(0xffffff,2);light.position.set(8,15,5);world.add(light);floor=new THREE.GridHelper(24,24,0x467b8a,0x2b4056);floor.position.set(6,0,-5);world.add(floor);const resize=new ResizeObserver(()=>{const width=host.clientWidth,height=host.clientHeight;renderer.setSize(width,height,false);camera.aspect=width/Math.max(1,height);camera.updateProjectionMatrix();draw();});resize.observe(host);orbit.addEventListener('change',draw);}
function geometry(o){if(o.geometry.kind==='sphere')return new THREE.SphereGeometry(o.geometry.radius_m,20,12);if(o.geometry.kind==='capsule')return new THREE.CapsuleGeometry(o.geometry.radius_m,2*o.geometry.half_length_m,8,16);const h=o.geometry.half_extents_m;return new THREE.BoxGeometry(h[0]*2,h[2]*2,h[1]*2);}
function clearMap(map){for(const m of map.values()){world.remove(m);m.geometry.dispose();m.material.dispose();}map.clear();}
function buildWorld(){initRenderer();clearMap(meshes);clearMap(ghosts);clearMap(paths);sceneData.objects.forEach((o,i)=>{const mesh=new THREE.Mesh(geometry(o),new THREE.MeshStandardMaterial({color:colors[i%colors.length],roughness:.65}));world.add(mesh);meshes.set(o.id,mesh);const active=comparison?.counterfactual||simulation;const points=active.frames.map(f=>{const p=f.objects.find(b=>b.id===o.id).position_m;return new THREE.Vector3(p[0],p[2],-p[1]);});const line=new THREE.Line(new THREE.BufferGeometry().setFromPoints(points),new THREE.LineBasicMaterial({color:colors[i%colors.length],transparent:true,opacity:.55}));world.add(line);paths.set(o.id,line);if(comparison){const ghost=new THREE.Mesh(geometry(baseline?.objects.find(b=>b.id===o.id)||o),new THREE.MeshBasicMaterial({color:0x70ebcb,wireframe:true,transparent:true,opacity:.65}));world.add(ghost);ghosts.set(o.id,ghost);}});}

function frameAt(result,t){const frames=result.frames;let lo=0,hi=frames.length-1;while(lo<hi){const m=Math.floor((lo+hi)/2);if(frames[m].t_s<t)lo=m+1;else hi=m;}const b=frames[lo];if(t===b.t_s)return b.objects;const a=frames[Math.max(0,lo-1)],f=b.t_s===a.t_s?0:(t-a.t_s)/(b.t_s-a.t_s);return a.objects.map((o,i)=>{const n=b.objects[i];return {...o,position_m:o.position_m.map((v,k)=>v+(n.position_m[k]-v)*f),orientation_wxyz:n.orientation_wxyz};});}
function place(map,rows){for(const o of rows){const m=map.get(o.id);if(!m)continue;const p=o.position_m;m.position.set(p[0],p[2],-p[1]);const q=o.orientation_wxyz;m.quaternion.copy(mapQ).multiply(new THREE.Quaternion(q[1],q[2],q[3],q[0])).multiply(mapQ.clone().invert());}}
function draw(){if(!simulation)return;const active=comparison?.counterfactual||simulation;const rows=frameAt(active,time);if(renderer){place(meshes,rows);if(comparison)place(ghosts,frameAt(comparison.baseline,time));for(const [id,path] of paths)path.visible=id===$('pi-object').value;renderer.render(world,camera);}$('pi-clock').textContent=time.toFixed(2)+' s';$('pi-time').value=time;const o=rows.find(x=>x.id===$('pi-object').value)||rows[0];$('pi-values').textContent=o?`${o.id} · XYZ ${o.position_m.map(v=>v.toFixed(3)).join(' / ')} m · velocity ${o.velocity_mps.map(v=>v.toFixed(3)).join(' / ')} m/s`:'';}
function drawCharts(result){const target=selected()?.id;const host=$('pi-charts');host.replaceChildren();if(!target)return;const series=[['Altitude (m)',o=>o.position_m[2]],['Vertical speed (m/s)',o=>o.velocity_mps[2]],['Horizontal speed (m/s)',o=>Math.hypot(o.velocity_mps[0],o.velocity_mps[1])],['Acceleration magnitude (m/s²)',o=>Math.hypot(...o.acceleration_mps2)]];for(const [label,get] of series){const values=result.frames.map(f=>[f.t_s,get(f.objects.find(o=>o.id===target))]);const low=Math.min(0,...values.map(v=>v[1])),high=Math.max(low+.001,...values.map(v=>v[1]));const svg=document.createElementNS('http://www.w3.org/2000/svg','svg');svg.setAttribute('viewBox','0 0 300 100');svg.setAttribute('role','img');svg.setAttribute('aria-label',label+' for '+target);const path=document.createElementNS(svg.namespaceURI,'path');path.setAttribute('d',values.map(([t,v],i)=>(i?'L':'M')+(8+284*t/sceneData.duration_s)+','+(90-75*(v-low)/(high-low))).join(' '));path.setAttribute('fill','none');path.setAttribute('stroke','#38c6d9');path.setAttribute('stroke-width','2');svg.append(path);const figure=document.createElement('figure'),caption=document.createElement('figcaption');caption.textContent=label+' · '+low.toFixed(2)+' to '+high.toFixed(2);figure.append(caption,svg);host.append(figure);}}
function updateEvidence(result){drawCharts(result);const events=$('pi-events');events.replaceChildren();for(const e of result.events){const item=document.createElement('li'),button=document.createElement('button');button.type='button';button.textContent=e.t_s.toFixed(3)+'s · '+e.kind+' · '+e.objects.join(' ↔ ')+' · '+e.method;button.onclick=()=>{time=e.t_s;playing=false;draw();};item.append(button);events.append(item);}if(!result.events.length){const item=document.createElement('li');item.textContent='No predicted contacts within this declared horizon. This is not a safety certification.';events.append(item);}$('pi-constraints').textContent=result.constraints.length?JSON.stringify(result.constraints,null,2):'No declared constraint violations detected.';$('pi-clearance').replaceChildren(...result.minimum_clearances.map(r=>{const row=document.createElement('tr');for(const v of [r.objects.join(' ↔ '),r.clearance_m.toFixed(4)+' m',r.at_s.toFixed(3)+' s',r.method]){const cell=document.createElement('td');cell.textContent=v;row.append(cell);}return row;}));}
$('pi-warehouse-variant').onchange=()=>action(async()=>{const choice=$('pi-warehouse-variant').value;await demo('warehouse');const forks=sceneData.objects.find(o=>o.id==='forks');if(choice==='early')forks.joint.start_s=0;if(choice==='fast')forks.joint.speed_mps=.65;if(choice==='unsafe')forks.joint.target_m=3.5;if(choice==='elevated'){forks.joint.start_s=0;sceneData.objects[0].waypoints.push({t_s:16,position_m:[7,4,.65]});}edit();loadEditor();await run();});
$('pi-object').onchange=()=>{clearReview();loadObject();draw();if(simulation)drawCharts(comparison?.counterfactual||simulation);};
$('pi-demo').onchange=()=>action(()=>demo($('pi-demo').value));
$('pi-apply-object').onclick=()=>action(applyObject);
$('pi-run').onclick=()=>action(run);
$('pi-compare').onclick=()=>action(async()=>{const ticket=workspaceScope.capture();if(!baseline)throw Error('Load a baseline first');const changes=sceneData.objects.map(o=>({object_id:o.id,pose:o.pose,physics:o.physics,geometry:o.geometry,...(o.waypoints?{waypoints:o.waypoints}:{}),...(o.angular_velocity_radps?{angular_velocity_radps:o.angular_velocity_radps}:{}),...(o.joint?{joint:o.joint}:{}),velocity_mps:o.velocity_mps||[0,0,0],acceleration_mps2:o.acceleration_mps2||[0,0,0]}));const compared=await call('counterfactuals/compare',{scene:baseline,changes});if(!workspaceScope.current(ticket))return;clearReview();comparison=compared;simulation=comparison.counterfactual;computedRevision=revision;$('pi-export-run').disabled=false;if(THREE)buildWorld();updateEvidence(simulation);status('Counterfactual recomputed; green wireframe shows the original baseline.');draw();});
$('pi-reset-baseline').onclick=()=>{if(sceneData){clearReview();baseline=clone(sceneData);comparison=null;if(renderer)clearMap(ghosts);status('Current scene set as comparison baseline.');}};
async function loadDocument(draft, setBaseline=false){
 const ticket=workspaceScope.capture();
 const validated=await call('scenes/prepare',{scene:draft});
 if(!workspaceScope.current(ticket))return;
 sceneData=validated.scene;
 if(setBaseline)baseline=clone(sceneData);
 edit();
 loadEditor();
 await run();
}
$('pi-source-apply').onclick=()=>action(()=>loadDocument(JSON.parse($('pi-source').value)));
$('pi-scene-file').onchange=event=>{
 const file=event.currentTarget.files[0];
 event.currentTarget.value='';
 if(!file)return;
 void action(async()=>{
  if(file.size>2*1024*1024)throw Error('Choose a JSON file up to 2 MiB.');
  const ticket=workspaceScope.capture();
  let value;
  try{value=JSON.parse((await file.text()).replace(/^\uFEFF/,''));}
  catch{throw Error('Choose a valid scene or run evidence JSON file.');}
  if(!workspaceScope.current(ticket))return;
  const draft=value?.schema_version===1 && value.simulation ? value.scene : value;
  await loadDocument(draft,true);
 });
};
$('pi-propose').onclick=()=>action(async()=>{const object=selected();if(!object)throw Error('Load a scene first');const version=revision;const result=await window.api('/api/v1/physics/propose',{method:'POST',body:JSON.stringify({profile:object.physics,description:$('pi-instruction').value})});if(result.status!==200)throw Error(result.body.error||'Physics proposal unavailable');if(version!==revision)throw Error('Scene changed while the proposal was running; no change applied.');proposal={...result.body,object_id:object.id,revision};$('pi-proposal').textContent=JSON.stringify(proposal,null,2);$('pi-approve').disabled=proposal.missing_parameters.length>0;status('Review the complete proposal and assumptions. Applying it requires your click.');});
$('pi-approve').onclick=()=>action(async()=>{const ticket=workspaceScope.capture();if(!proposal||proposal.revision!==revision||proposal.missing_parameters.length)throw Error('Proposal expired after a scene edit');const candidate=clone(sceneData);const body=candidate.objects.find(o=>o.id===proposal.object_id);body.physics=clone(proposal.profile);body.physics_provenance='MODEL_DERIVED';candidate.assumptions.push(...proposal.assumptions);const validated=await call('scenes/prepare',{scene:candidate});if(!workspaceScope.current(ticket))return;sceneData=validated.scene;edit();loadEditor();await run();});
$('pi-save').onclick=()=>action(async()=>{const result=await window.api('/api/v1/scenes/create',{method:'POST',body:JSON.stringify({name:sceneData.name,scene:sceneData})});if(result.status>=300)throw Error(result.body.error||'Cloud save unavailable');status('Saved to your authenticated FrontierSight workspace.');});
function downloadJson(value,filename){
 const blob=new Blob([JSON.stringify(value,null,2)],{type:'application/json'});
 const url=URL.createObjectURL(blob),link=document.createElement('a');
 link.href=url;link.download=filename;link.click();
 setTimeout(()=>URL.revokeObjectURL(url),1000);
}
$('pi-export').onclick=()=>{if(sceneData)downloadJson(sceneData,'frontiersight-scene-3d.json');};
$('pi-export-run').onclick=()=>{
 if(!sceneData||!simulation||computedRevision!==revision)return;
 const run={
  schema_version:1,
  exported_at:new Date().toISOString(),
  provenance:'DETERMINISTIC',
  scene:sceneData,
  simulation,
  comparison:comparison ? {baseline_scene:baseline,result:comparison} : null,
 };
 downloadJson(run,'frontiersight-run-evidence.json');
};
$('pi-time').oninput=()=>{time=Number($('pi-time').value);playing=false;draw();};$('pi-play').onclick=()=>{playing=!playing;$('pi-play').textContent=playing?'Pause':'Play';};
$('pi-camera').onchange=()=>{if(!camera)return;const poses={perspective:[13,10,13],top:[5,22,-4],side:[5,4,18],front:[22,4,-4]};camera.position.set(...poses[$('pi-camera').value]);camera.up.set(0,1,0);camera.lookAt(orbit.target);orbit.update();draw();};
function animate(now){if(playing&&simulation&&root.classList.contains('on')){time=Math.min(sceneData.duration_s,time+(now-last)/1000*Number($('pi-rate').value));if(time>=sceneData.duration_s){playing=false;$('pi-play').textContent='Play';}draw();}last=now;requestAnimationFrame(animate);}requestAnimationFrame(animate);
const observer=new MutationObserver(()=>{if(root.classList.contains('on')){if(!sceneData)action(()=>demo('warehouse'));else draw();}});observer.observe(root,{attributes:true,attributeFilter:['class']});if(root.classList.contains('on'))action(()=>demo('warehouse'));
window.frontierPhysical={reset:()=>{clearReview();workspaceScope.invalidate();computedRevision=-1;$('pi-export-run').disabled=true;sceneData=null;baseline=null;simulation=null;comparison=null;proposal=null;revision++;playing=false;if(renderer){clearMap(meshes);clearMap(ghosts);clearMap(paths);renderer.render(world,camera);}$('pi-source').value='';$('pi-profile').value='';$('pi-object').replaceChildren();$('pi-events').replaceChildren();$('pi-values').textContent='';$('pi-charts').replaceChildren();$('pi-clearance').replaceChildren();$('pi-constraints').textContent='';$('pi-parent').textContent='';for(const id of ['pi-position','pi-orientation','pi-velocity','pi-acceleration','pi-joint','pi-waypoints','pi-geometry','pi-instruction','pi-proposal']){const element=$(id);if('value' in element)element.value='';else element.textContent='';}status('Workspace changed; private scene cleared. Select a demonstration or load your scene.');},load:async scene=>action(async()=>{const ticket=workspaceScope.capture();const loaded=await call('scenes/prepare',{scene});if(!workspaceScope.current(ticket))return;sceneData=loaded.scene;baseline=clone(sceneData);edit();loadEditor();await run();}),upgrade:async scene=>action(async()=>{const ticket=workspaceScope.capture();const result=await call('scenes/upgrade',{scene});if(!workspaceScope.current(ticket))return;sceneData=result.scene;baseline=clone(sceneData);edit();loadEditor();await run();window.goto('physical');})};

// Keep the result tied to exactly one computed run and one selected body.
function clearReview(){
 $('pi-review-data').hidden=true;
 $('pi-review-summary').textContent='';
 $('pi-review-metrics').replaceChildren();
 $('pi-review-rows').replaceChildren();
 $('pi-review-save').onclick=null;
 $('pi-review-status').textContent='Select a component to review its last computed run.';
}
function showReview(result,active){
 const fixed=n=>n.toFixed(3);
 const values=[['Travel',result.travel_m,'m'],['Total ascent',result.rise_m,'m'],
  ['Net elevation',result.net_m,'m'],['Rotation',result.rotation_rad,'rad'],
  ['Root elevation',result.carrier_elevation_m,'m'],
  ...result.joints.map(j=>[j.joint+' lift',j.elevation_m,'m'])];
 $('pi-review-metrics').replaceChildren(...values.map(([name,n,unit])=>{
  const item=document.createElement('div'),term=document.createElement('dt'),value=document.createElement('dd');
  term.textContent=name;
  value.textContent=fixed(n)+' '+unit;
  item.append(term,value);
  return item;
 }));
 $('pi-review-rows').replaceChildren(...result.cues.map(cue=>{
  const row=document.createElement('tr'),event=document.createElement('th'),when=document.createElement('td'),cell=document.createElement('td'),jump=document.createElement('button');
  event.scope='row';
  event.textContent=cue.label;
  when.textContent=fixed(cue.t_s);
  jump.type='button';
  jump.textContent=fixed(cue.sample_s)+' s';
  jump.setAttribute('aria-label','Jump to '+cue.label+' at sample '+jump.textContent);
  jump.onclick=()=>{
   if(active!==simulation||computedRevision!==revision||result.object_id!==selected()?.id)return;
   playing=false;
   $('pi-play').textContent='Play';
   time=active.frames[cue.frame].t_s;
   draw();
   $('pi-review-status').textContent=result.object_id+' · '+cue.label+' · sample '+cue.frame+' at '+fixed(time)+' s';
  };
  cell.append(jump);
  row.append(event,when,cell);
  return row;
 }));
 $('pi-review-summary').textContent=result.summary;
 $('pi-review-save').onclick=()=>downloadJson(result,'frontiersight-motion-'+result.object_id+'.json');
 $('pi-review-status').textContent=result.object_id+' · '+result.cues.length+' replay cues · simulation only';
 $('pi-review-data').hidden=false;
}
$('pi-review').onclick=()=>action(async()=>{
 const active=simulation,id=selected()?.id,version=revision;
 clearReview();
 if(!active||!id||computedRevision!==version)throw Error('Recompute a scene before reviewing it.');
 const result=await call('evidence/motion',{scene:clone(active.scene),object_id:id});
 if(revision!==version||simulation!==active||id!==selected()?.id)return;
 if(result.source_digest!==active.source_digest||result.object_id!==id)throw Error('Run changed. Recompute the scene before reviewing it.');
 showReview(result,active);
});
