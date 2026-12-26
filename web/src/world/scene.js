/* Local height-field renderer. x east, z south, y up, coordinates in km.
 * The basin below the full shoreline is estimated, not a survey. See DATA_LICENSES.md.
 * Model, player and reference curves share the same geometry and natural water.
 * Colours only distinguish the illuminated edges. */
function makeScene(canvas,DEM){
const gl=canvas.getContext('webgl',{antialias:true,alpha:false,powerPreference:'low-power'});
if(!gl||!gl.getExtension('OES_element_index_uint'))return null;
const resources=[], programs=[];
const HP='precision highp float;precision highp int;\n';
const LIB=`
float h21(vec2 p){vec3 a=fract(vec3(p.xyx)*.1031);a+=dot(a,a.yzx+33.33);return fract((a.x+a.y)*a.z);}
float vn(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(h21(i),h21(i+vec2(1,0)),f.x),mix(h21(i+vec2(0,1)),h21(i+vec2(1,1)),f.x),f.y);}
float fbm(vec2 p){float s=0.,a=.5;for(int i=0;i<4;i++){s+=a*vn(p);p=p*2.03+17.7;a*=.5;}return s;}
uniform vec3 uEye,uSun,uSunC,uSkyT,uSkyH;uniform float uT,uRain,uDry,uFog,uMist,uMistY;uniform vec4 uExt;
vec3 sky(vec3 d){float h=clamp(d.y,0.,1.);float az=dot(normalize(d.xz+1e-5),normalize(uSun.xz))*.5+.5;az=az*az*(1.-uRain);
 vec3 hz=mix(uSkyH,uSunC*vec3(.40,.38,.40),az*.85);vec3 c=mix(hz,uSkyT,pow(h,.5+.25*az));float s=max(dot(d,uSun),0.);
 return c+uSunC*(pow(s,5.)*.20+pow(s,60.)*.45)*(1.-uRain*.85);}
vec3 islandAir(vec3 c,vec3 p,float mk){vec3 v=p-uEye;float d=length(v);vec3 dir=v/d;
 float f=1.-exp(-pow(d*uFog,1.5));vec3 fc=sky(normalize(vec3(dir.x,max(dir.y,.02),dir.z)));
 float m=exp(-max(p.y-uMistY,0.)*uMist)*(.35+.9*fbm(p.xz*uMist*.55+vec2(uT*.012,uT*.007)));m=clamp(m*(.22+uRain*.28),0.,.8)*smoothstep(0.,1.,d*uFog*1.6)*mk;
 vec2 b=(abs(p.xz)-uExt.xy)/uExt.z;f=max(f,smoothstep(-1.,0.,max(b.x,b.y))*uExt.w);
 c=mix(c,mix(uSkyH,uSunC,.22)*(1.-uRain*.35),m);return mix(c,fc,clamp(f,0.,1.));}
vec3 air(vec3 c,vec3 p,float mist) {
  if (uExt.w<.5) return islandAir(c,p,mist);
  float d=length(p-uEye);
  float f=smoothstep(4.6,16.,d);
  float rim=smoothstep(.52,.96,max(abs(p.x)/uExt.x,abs(p.z)/uExt.y));
  float haze=mix(.04,.69,f)+.1*mist*exp(-max(p.y-.46,0.)*3.)*f;
  vec3 glow=mix(vec3(.14,.245,.305),vec3(.83,.55,.33),smoothstep(-.8,.2,normalize(p-uEye).z));
  float storm=uRain*smoothstep(.8,13.,d);
  glow=mix(glow,vec3(.19,.32,.39),max(uRain,.5*(1.-uDry)));
  c=mix(c,c*vec3(.86,1.09,1.14),1.-uDry);
  return mix(c,glow,clamp(max(haze*.78+storm*.47,rim),0.,1.));
}
vec3 tone(vec3 c){
  c=max(c*1.1,0.);
  c=(c*(2.51*c+.03))/(c*(2.43*c+.59)+.14);
  return mix(vec3(.028,.065,.079),vec3(.99,.978,.934),pow(clamp(c,0.,1.),vec3(.51)));
}
`;
function prog(vs,fs){const p=gl.createProgram();for(const[t,s]of[[gl.VERTEX_SHADER,vs],[gl.FRAGMENT_SHADER,fs]]){const o=gl.createShader(t);gl.shaderSource(o,HP+s);gl.compileShader(o);if(!gl.getShaderParameter(o,gl.COMPILE_STATUS))throw Error(gl.getShaderInfoLog(o)+'\n'+s);gl.attachShader(p,o);gl.deleteShader(o)}
 gl.bindAttribLocation(p,0,'a0');gl.bindAttribLocation(p,1,'a1');gl.bindAttribLocation(p,2,'a2');gl.linkProgram(p);if(!gl.getProgramParameter(p,gl.LINK_STATUS))throw Error(gl.getProgramInfoLog(p));
 programs.push(p);const u={};for(let i=0;i<gl.getProgramParameter(p,gl.ACTIVE_UNIFORMS);i++){const n=gl.getActiveUniform(p,i).name;u[n]=gl.getUniformLocation(p,n)}return{p,u}}
/* a0 = x, h(公尺), z, 陰影   a1 = 法線 x, 法線 z, 遮蔽, 沿河距離   a2 = 下游, 上游, 引水道, 湖編號 */
const TVS=`attribute vec4 a0,a1,a2;uniform mat4 uM;uniform float uEx,uRise;varying vec3 vP,vN;varying vec4 vA,vR;varying float vH;
void main(){vH=a0.y;vP=vec3(a0.x,a0.y*uEx*uRise,a0.z);vN=vec3(a1.x,sqrt(max(0.,1.-dot(a1.xy,a1.xy))),a1.y);vA=vec4(a0.w,a1.z,a1.w,0.);vR=a2;gl_Position=uM*vec4(vP,1.);}`;
const terrain=prog(TVS,LIB+`varying vec3 vP,vN;varying vec4 vA,vR;varying float vH;
uniform vec4 uLv,uFull;uniform float uPast;uniform vec3 uFlow,uTint,uChanT;uniform float uIsl;
void main(){
  if(uIsl>.5) {
 vec3 n=normalize(vN);float sl=1.-n.y;
 float k=uIsl>.5?1.4:26.,dE=length(vP-uEye);float t1=fbm(vP.xz*k),far=1./(1.+dE*uFog*3.),t2=mix(.5,vn(vP.xz*k*4.3),far);
 float near=clamp(1.6-dE*uFog*1.5,0.,1.),cr=mix(.5,vn(vP.xz*k*9.)*.6+vn(vP.zx*k*17.+3.)*.4,near); // 樹冠：靠近才看得到
 n=normalize(n+vec3(vn(vP.xz*k*3.1)-.5,0.,vn(vP.zx*k*3.1+9.)-.5)*(uIsl>.5?.34:.50)+vec3(vn(vP.xz*k*8.)-.5,0.,vn(vP.zx*k*8.+4.)-.5)*(uIsl>.5?.30:.55)*near);
 vec3 c;
  c=mix(vec3(.215,.30,.165),vec3(.14,.29,.15),smoothstep(10.,240.,vH+t1*220.));c=mix(c,c*vec3(1.25,1.08,.8),step(.55,vn(floor(vP.xz*.9)*1.7))*.35*(1.-smoothstep(30.,120.,vH)));
  c=mix(c,vec3(.085,.30,.235),smoothstep(260.,1100.,vH+t1*420.));
  c=mix(c,vec3(.10,.27,.36),smoothstep(1500.,2700.,vH+t1*500.));
  c=mix(c,vec3(.62,.70,.72),smoothstep(2850.,3700.,vH+t1*350.));
  float rg=1.-abs(fbm(vP.xz*.62+7.)*2.-1.);c*=.70+.36*t2+.22*rg;c=mix(c,c*vec3(.80,.86,.84),smoothstep(.10,.45,sl));c=mix(vec3(dot(c,vec3(.3,.55,.15))),c,.84);
 float nl=max(dot(n,uSun),0.),sh=mix(vA.x,1.,uRain*.8);
 vec3 amb=mix(uSkyT,uSkyH,.45)*(.55+.45*n.y)*vA.y;vec3 L=uSunC*nl*sh*(1.-uRain*.72)+amb*(uIsl>.5?1.05:.95)+vec3(.10,.08,.05)*(1.-n.y);
 vec3 col=c*L*1.55;
   gl_FragColor=vec4(tone(air(col,vP,1.)),1.);
   return;
  }
  vec2 xz=vP.xz;
  float d=length(vP-uEye), detail=1.-smoothstep(5.,10.,d);
  float grove=vn(xz*5.3+4.);
  float grain=vn(xz*24.+vn(xz*3.1)*.7);
  float brush=vn(vec2(xz.x*91.-xz.y*26.,xz.y*94.+xz.x*26.));
  float crown=mix(.5,brush,detail);
  vec3 n=normalize(vN);
  float slope=1.-n.y;
  vec3 leaf=mix(vec3(.011,.05,.048),vec3(.093,.161,.084),grove*.63+grain*.37);
  leaf=mix(leaf,vec3(.18,.154,.069),.67*smoothstep(.52,.84,grove)*smoothstep(.25,.9,grain));
  leaf=mix(leaf,vec3(.03,.098,.112),.48*smoothstep(380.,840.,vH));
  leaf*=.55+.64*crown+.35*grain;
  leaf=mix(leaf*vec3(.8,1.27,1.2),leaf*vec3(1.32,1.04,.79),uDry);
  float stone=smoothstep(.26,.57,slope+grain*.13);
  vec3 c=mix(leaf,vec3(.16,.14,.105)*(.62+.58*grain+.35*crown),stone*.75);
  n=normalize(n+vec3(grain-.5,0.,crown-.5)*(.37+.52*detail));
  float sh=mix(.08+.92*vA.x,1.,uRain*.78);
  float nl=max(dot(n,uSun),0.);
  vec3 lit=vec3(.21,.34,.40)*(.68+.32*n.y)*vA.y+uSunC*sh*nl;
  c*=lit;
  if(vR.w>.45 && vH<uFull.x+2.){
    float h=uFull.x-vH;
    float bands=fract((h+.66*grain+.39*crown)/6.7);
    float line=smoothstep(.71,.94,bands)-smoothstep(.94,1.,bands);
    vec3 clay=mix(vec3(.69,.489,.28),vec3(.32,.143,.068),smoothstep(0.,54.,h));
    clay*=.84+.23*grain+.11*crown-.29*line+.085*bands;
    clay*=.65+.35*smoothstep(.3,3.2,vH-uLv.x);
    c=mix(c,clay*(lit*.74+vec3(.31,.23,.16)),smoothstep(-1.8,1.,h));
    float marker=1.-smoothstep(.55,1.6,abs(vH-uPast));
    c=mix(c,vec3(1.06,.94,.72),marker*.84);
  }
  if(vR.x>.001 && uFlow.y>0.){
    float a=1.-vR.x, w=.12+.83*uFlow.y;
    float flow=vn(vec2(vA.z*14.-uT*1.85,a*10.));
    vec3 stream=mix(vec3(.024,.175,.188),vec3(.42,.66,.59),flow*.84);
    stream+=smoothstep(.64,.9,flow)*.42;
    c=mix(c,stream*(.75+.36*sh),1.-smoothstep(w*.58,w,a));
  }
  gl_FragColor=vec4(tone(air(c,vP,1.)),1.);
}`);
const water=prog(`attribute vec4 a0,a1,a2;uniform mat4 uM;uniform float uEx,uLevel;varying vec3 vP;varying float vD;
void main(){vD=uLevel-a0.y;vP=vec3(a0.x,uLevel*uEx,a0.z);gl_Position=uM*vec4(vP,1.);}`,LIB+`varying vec3 vP;varying float vD;uniform vec3 uTint,uEdge;uniform float uSea,uFoam;
void main(){
  if(vD<0.) discard;
  if(uSea>.5) {
 vec3 v=normalize(vP-uEye);float dist=length(vP-uEye);float k=uSea>.5?.55:9.;vec2 q=vP.xz*k;
 float e=.12;vec2 w1=vec2(uT*.22,uT*.13),w2=vec2(-uT*.16,uT*.2);
 float a=vn(q+w1)+.5*vn(q*2.7+w2),bx=vn(q+vec2(e,0)+w1)+.5*vn((q+vec2(e,0))*2.7+w2),bz=vn(q+vec2(0,e)+w1)+.5*vn((q+vec2(0,e))*2.7+w2);
 float amp=(uSea>.5?.035:.03)*(1.+uRain*1.6)/(1.+dist*uFog*(uSea>.5?14.:5.));vec3 n=normalize(vec3(-(bx-a)/e*amp,1.,-(bz-a)/e*amp));
 vec3 r=reflect(v,n);r.y=abs(r.y);float f=.03+.97*pow(1.-max(dot(-v,n),0.),5.);
 float dp=clamp(vD/(uSea>.5?70.:45.),0.,1.);
 vec3 shal=mix(uTint*1.7,vec3(.32,.62,.60),uSea>.5?.6:.28),deep=uTint*(uSea>.5?.42:.62);
 vec3 c=mix(shal,deep,pow(dp,.55))*(uSea>.5?.75:1.05-uRain*.25);
 c=mix(c,sky(normalize(r)),clamp(f,0.,uSea>.5?.75:.5));
 if(uSea>.5){float sp=vn(vP.xz*vec2(.16,.5)+uT*.10)*vn(vP.xz*.9-uT*.16);vec2 sd=normalize(uSun.xz),vd=normalize(v.xz);c+=uSunC*smoothstep(.30,.62,sp)*pow(max(dot(sd,vd),0.),6.)*.10*(1.-uRain);c*=.93+.14*vn(vP.xz*.035+uT*.02);}
 float g=pow(max(dot(normalize(r),uSun),0.),uSea>.5?120.:260.);c+=uSunC*g*(uSea>.5?.9:1.6)*(1.-uRain*.95);
    float foam=1.-smoothstep(1.,8.,vD+(vn(vP.xz*1.8+uT*.12)-.5)*6.);
    c=mix(c,vec3(.84,.95,.97),foam*.86);
    gl_FragColor=vec4(tone(air(c,vP,0.)),1.);
    return;
  }
  vec2 p=vec2(vP.x*.63+vP.z*.78,vP.x*.78-vP.z*.63);
  vec2 wind=p*vec2(8.,66.);
  float a=vn(wind+vec2(uT*.13,uT*.63));
  float b=vn(wind*vec2(2.8,1.88)-vec2(.27,uT*.84));
  float swell=vn(p*vec2(3.,9.)+uT*.08);
  float sparkle=smoothstep(.67,.9,a*.56+b*.44);
  vec3 v=normalize(vP-uEye);
  float light=pow(max(.0,dot(normalize(v.xz),vec2(.94,-.342))),13.);
  vec3 c=mix(vec3(.074,.335,.312),vec3(.004,.091,.137),smoothstep(0.,29.,vD));
  c*=.78+.31*swell+.19*a;
  c+=vec3(.015,.061,.066)*(a+b-.82);
  c+=vec3(.92,.72,.42)*light*(sparkle*.79+.09*swell);
  vec3 n=normalize(vec3(.09*(a-.5),1.,.11*(b-.5)));
  vec3 r=reflect(v,n);
  c=mix(c,sky(r),.04+.58*pow(clamp(1.+dot(v,n),0.,1.),3.));
  if (uRain>.015) {
    vec2 grid=vP.xz*39.;
    float key=h21(floor(grid)),age=fract(uT*1.69+key);
    float ring=abs(length(fract(grid)-.5)-.46*age);
    c+=(1.-smoothstep(.005,.087,ring))*(1.-age)*uRain*.58*step(.32,key);
  }
  float edge=1.-smoothstep(.46,3.5,vD+(a-.5)*.58);
  c=mix(c,uEdge,edge*.98);
  gl_FragColor=vec4(tone(air(c,vP,.16)),1.);
}`);
const skyP=prog(`attribute vec4 a0;varying vec2 vQ;void main(){vQ=a0.xy;gl_Position=vec4(a0.xy,.9999,1.);}`,LIB+`varying vec2 vQ;uniform vec3 uF,uR,uU;uniform vec2 uTan;
void main(){vec3 d=normalize(uF+uR*vQ.x*uTan.x+uU*vQ.y*uTan.y);vec3 c=sky(d);
 if(d.y>.0){vec2 p=d.xz/(d.y+.09);float cl=fbm(p*.9+uT*.006);cl=smoothstep(.62-uRain*.34,.95-uRain*.2,cl)*smoothstep(0.,.16,d.y);c=mix(c,mix(vec3(1.05,1.,.95),vec3(.30,.36,.41),uRain),cl*(.42+uRain*.4));}
 gl_FragColor=vec4(tone(c),1.);}`);
/* 簡單幾何：壩體和玻璃水管 */
const solid=prog(`attribute vec4 a0,a1;uniform mat4 uM;uniform vec3 uO,uS;uniform vec2 uDir;varying vec3 vP,vN;varying float vY;
void main(){vec3 q=a0.xyz*uS;vec3 p=uO+vec3(q.x*uDir.x-q.z*uDir.y,q.y,q.x*uDir.y+q.z*uDir.x);vec3 m=a1.xyz;vN=vec3(m.x*uDir.x-m.z*uDir.y,m.y,m.x*uDir.y+m.z*uDir.x);vP=p;vY=a0.y;gl_Position=uM*vec4(p,1.);}`,
LIB+`varying vec3 vP,vN;varying float vY;uniform vec3 uC;uniform float uGlow,uA;
void main(){vec3 n=normalize(vN),v=normalize(uEye-vP);float r=pow(max(0.,1.-abs(dot(n,v))),2.);vec3 c;
 if(uGlow>.5){c=uC*(.75+.35*vY)+vec3(1)*r*.35;gl_FragColor=vec4(pow(clamp(c,0.,1.),vec3(.85)),uA*(.55+.45*r+(.2*smoothstep(.93,1.,vY))));}
 else{c=uC*(uSunC*max(dot(n,uSun),0.)*(1.-uRain*.7)+mix(uSkyT,uSkyH,.5)*.9)*1.5;c*=.93+.07*step(.5,fract(vY*7.));gl_FragColor=vec4(tone(air(c,vP,.5)),uA);}}`);
// An unbroken sheet below each opening. Its endpoints are fixed to the
// panel and the foot of the dam. The animation is illustrative.
const fall=prog(`attribute vec4 a0;uniform mat4 uM;uniform vec3 uO,uEnd;
uniform vec2 uDir;uniform float uT2,uPow;varying vec2 vFlow;
void main(){
 float t=a0.x;
 vec3 p=mix(uO,uEnd,t);
 p.y+=(uO.y-uEnd.y+.014)*t*(1.-t);
 p.xz+=vec2(-uDir.y,uDir.x)*a0.y*(.017+.010*uPow+.012*t*t);
 p.y+=.002*sin(t*31.-uT2*16.)*t;
 vFlow=a0.xy;
 gl_Position=uM*vec4(p,1.);
}`,`varying vec2 vFlow;uniform float uT2;
void main(){
 float t=vFlow.x,s=vFlow.y;
 float white=.36+.18*cos(28.*t-13.*uT2+2.*sin(s*6.))+.14*sin(12.*s+8.*t-2.*uT2);
 float edge=smoothstep(.68,1.,abs(s));
 vec3 tint=mix(vec3(.20,.57,.65),vec3(.91,1.,1.),clamp(white+edge*.34+.46*t*t,0.,1.));
 gl_FragColor=vec4(tint,(.92-.14*edge)*(1.-smoothstep(.88,1.,t)));
}`);
const jet=prog(`attribute vec4 a0;uniform mat4 uM;uniform vec3 uO;uniform vec2 uDir;uniform float uT2,uPow,uPx;varying float vL;
void main(){float t=fract(a0.x+uT2*.55);vL=t;float sp=(.7+.6*a0.y)*uPow;vec2 o=uDir*sp*t+vec2(-uDir.y,uDir.x)*(a0.z-.5)*(.25+.9*t)*uPow*.6;float y=.32*uPow*t-(.62*uPow+.02)*t*t;gl_Position=uM*vec4(uO+vec3(o.x,y+a0.w*.03*t,o.y),1.);gl_PointSize=clamp(uPx*(.5+1.3*t)*uPow/gl_Position.w,1.,26.);}`,
`varying float vL;uniform vec3 uC;void main(){float d=length(gl_PointCoord-.5)*2.;gl_FragColor=vec4(mix(vec3(1),uC,.12),(1.-smoothstep(.1,1.,d))*(1.-vL)*.55);}`);
const vbo=(d,t=gl.ARRAY_BUFFER)=>{const b=gl.createBuffer();resources.push(b);gl.bindBuffer(t,b);gl.bufferData(t,d,gl.STATIC_DRAW);return b};
const quad=vbo(new Float32Array([-1,-1,0,1,1,-1,0,1,-1,1,0,1,1,1,0,1]));
const box=(()=>{const v=[];const F=[[[1,0,0],[1,-1],[0,1]],[[-1,0,0]],[[0,1,0]],[[0,0,1]],[[0,0,-1]]];
 const add=(p,n)=>v.push(p[0],p[1],p[2],1,n[0],n[1],n[2],0),f=(a,b,c,d,n)=>{for(const p of[a,b,c,c,b,d])add(p,n)};
 f([1,0,-1],[1,0,1],[1,1,-1],[1,1,1],[1,0,0]);f([-1,0,1],[-1,0,-1],[-1,1,1],[-1,1,-1],[-1,0,0]);f([-1,1,-1],[1,1,-1],[-1,1,1],[1,1,1],[0,1,0]);f([-1,0,1],[1,0,1],[-1,1,1],[1,1,1],[0,0,1]);f([1,0,-1],[-1,0,-1],[1,1,-1],[-1,1,-1],[0,0,-1]);
 return{b:vbo(new Float32Array(v)),n:v.length/8}})();
let sd=5;const rnd=()=>(sd=sd*16807%2147483647)/2147483647;
const fallB=(()=>{
  const v=[]
  for(let i=0;i<=24;i++)v.push(i/24,-1,i/24,1)
  return vbo(new Float32Array(v))
})()
const NJ=520,jetB=(()=>{const v=[];for(let i=0;i<NJ*4;i++)v.push(rnd());return vbo(new Float32Array(v))})();
/* 解開高程 */
const G={};
function load(id){if(G[id])return G[id];const D=DEM[id],W=D.w,H=D.h,n=W*H,isl=id==='taiwan',d=D.z,z=new Float32Array(n),q=D.q||1;
 let c0=0;for(let y=0;y<H;y++){c0+=d[y*W];let c=c0;for(let x=0;x<W;x++){if(x)c+=d[y*W+x];z[y*W+x]=c*q}}
 const la=(D.bbox[0]+D.bbox[1])/2,cx=isl?(D.bbox[3]-D.bbox[2])*111.32*Math.cos(la*Math.PI/180)/W:D.cx,cz=isl?(D.bbox[1]-D.bbox[0])*111.32/H:D.cell,ex=isl?.0050:.0021;
 const px=x=>(x+.5-W/2)*cx,pz=y=>(y+.5-H/2)*cz,sun=isl?SUN.isl:SUN.val;
 // 河道：到折線的距離變成 0..1
 const riv=[0,1,2].map(()=>new Float32Array(n)),dist=new Float32Array(n);
 if(!isl)[D.down,D.up,D.chan].forEach((p,k)=>{if(!p)return;let s=0;const R=5;for(let i=1;i<p.length;i++){const[a,b]=p[i-1],[c,e]=p[i],dx=c-a,dy=e-b,L=Math.hypot(dx,dy)||1e-6;for(let y=Math.max(0,Math.floor(Math.min(b,e)-R));y<=Math.min(H-1,Math.max(b,e)+R);y++)for(let x=Math.max(0,Math.floor(Math.min(a,c)-R));x<=Math.min(W-1,Math.max(a,c)+R);x++){const t=Math.max(0,Math.min(1,((x-a)*dx+(y-b)*dy)/L/L)),r=1-Math.hypot(x-a-dx*t,y-b-dy*t)/R,j=y*W+x;if(r>riv[k][j]){riv[k][j]=r;dist[j]=(s+t*L)*cz}}s+=L}});
 const lk=new Uint8Array(n),idxL=[];(D.lakes||[]).forEach((l,k)=>{let p=0,on=0;for(const r of l.rle){const e=p+r;if(on)lk.fill(k+1,p,e);p=e;on^=1}});
 // 河床挖一點，讓水看起來在谷底
 const f=new Float32Array(n*12);
 if(isl)for(let y=0;y<H;y++)for(let x=0;x<W;x++){const i=y*W+x,e=Math.min(x,y,W-1-x,H-1-y)/12;if(z[i]<0&&e<1)z[i]=Math.min(z[i],-240*(1-e))}
 // 陰影：往太陽方向走，看有沒有被擋住
 const sl=Math.hypot(sun[0],sun[2]),ux=sun[0]/sl/cx,uz=sun[2]/sl/cz,stp=Math.min(cx,cz)*1.1,rise=sun[1]/sl*stp/ex;
 let bl=z.slice();for(let k=0;k<2;k++){const R=isl?3:6,t=new Float32Array(n);for(let y=0;y<H;y++){let s=0,c=0;for(let x=-R;x<W;x++){if(x+R<W){s+=bl[y*W+x+R];c++}if(x-R-1>=0){s-=bl[y*W+x-R-1];c--}if(x>=0)t[y*W+x]=s/c}}for(let x=0;x<W;x++){let s=0,c=0;for(let y=-R;y<H;y++){if(y+R<H){s+=t[(y+R)*W+x];c++}if(y-R-1>=0){s-=t[(y-R-1)*W+x];c--}if(y>=0)bl[y*W+x]=s/c}}}
 const at=(x,y)=>z[Math.max(0,Math.min(H-1,y))*W+Math.max(0,Math.min(W-1,x))];
 for(let y=0;y<H;y++)for(let x=0;x<W;x++){const i=y*W+x,o=i*12;let nx=-(at(x+1,y)-at(x-1,y))*ex/2/cx,nz=-(at(x,y+1)-at(x,y-1))*ex/2/cz;const m=Math.hypot(nx,1,nz);
  let sh=1;for(let k=1;k<46;k++){const X=x+ux*stp*k,Y=y+uz*stp*k;if(X<0||Y<0||X>=W||Y>=H)break;const g=z[(Y|0)*W+(X|0)]-(z[i]+rise*k);if(g>0){sh=Math.min(sh,Math.max(0,1-g/(isl?160:30)));if(!sh)break}}
  f.set([px(x),z[i],pz(y),sh,nx/m,nz/m,Math.max(.35,Math.min(1.15,1+(z[i]-bl[i])/(isl?1500:260))),dist[i],riv[0][i],riv[1][i],riv[2][i],lk[i]],o)}
 const ix=new Uint32Array((W-1)*(H-1)*6);let k=0;for(let y=0;y<H-1;y++)for(let x=0;x<W-1;x++){const a=y*W+x;ix[k++]=a;ix[k++]=a+W;ix[k++]=a+1;ix[k++]=a+1;ix[k++]=a+W;ix[k++]=a+W+1}
 const lakes=(D.lakes||[]).map((l,q)=>{const v=[];for(let y=0;y<H-1;y++)for(let x=0;x<W-1;x++){const a=y*W+x;if(lk[a]===q+1&&lk[a+1]===q+1&&lk[a+W]===q+1&&lk[a+W+1]===q+1)v.push(a,a+W,a+1,a+1,a+W,a+W+1)}return{i:vbo(new Uint32Array(v),gl.ELEMENT_ARRAY_BUFFER),n:v.length,full:l.full,lv:l.lv,c:[px(l.c[0]),pz(l.c[1])]}});
 const big=2600,sk=isl?vbo(new Float32Array([-big,-240,-big,1,0,0,1,0,0,0,0,0, big,-240,-big,1,0,0,1,0,0,0,0,0, -big,-240,big,1,0,0,1,0,0,0,0,0, big,-240,big,1,0,0,1,0,0,0,0,0])):null;
 const ll=(a,o)=>[px((o-D.bbox[2])/(D.bbox[3]-D.bbox[2])*W-.5),pz((D.bbox[1]-a)/(D.bbox[1]-D.bbox[0])*H-.5)],hAt=(X,Z)=>at(Math.round(X/cx+W/2-.5),Math.round(Z/cz+H/2-.5));
 return G[id]={id,isl,W,H,cx,cz,ex,D,v:vbo(f),i:vbo(ix,gl.ELEMENT_ARRAY_BUFFER),n:ix.length,lakes,sk,ll,hAt,p:q=>[px(q[0]),pz(q[1])],sun}}
const nrm=a=>{const l=Math.hypot(...a);return a.map(v=>v/l)},SUN={isl:nrm([.42,.40,.80]),val:nrm([.74,.42,.42])};
const cross=(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]];
function cam(c,asp){const cp=Math.cos(c.pitch),e=[c.t[0]+Math.sin(c.yaw)*cp*c.d,c.t[1]+Math.sin(c.pitch)*c.d,c.t[2]+Math.cos(c.yaw)*cp*c.d],F=nrm([c.t[0]-e[0],c.t[1]-e[1],c.t[2]-e[2]]),R=nrm(cross(F,[0,1,0])),U=cross(R,F);
 const ty=Math.tan((c.fov||.62)/2),tx=ty*asp,n=c.d*.02,f=c.d*40,a=(f+n)/(n-f),b=2*f*n/(n-f),sx=1/tx,sy=1/ty,ox=c.ox||0,oy=c.oy||0; // ox, oy：把主角移離文字
 const V=[R[0],U[0],-F[0],0,R[1],U[1],-F[1],0,R[2],U[2],-F[2],0,-R[0]*e[0]-R[1]*e[1]-R[2]*e[2],-U[0]*e[0]-U[1]*e[1]-U[2]*e[2],F[0]*e[0]+F[1]*e[1]+F[2]*e[2],1],P=[sx,0,0,0,0,sy,0,0,-ox,-oy,a,-1,0,0,b,0],M=new Float32Array(16);
 for(let i=0;i<4;i++)for(let j=0;j<4;j++){let s=0;for(let k=0;k<4;k++)s+=P[k*4+j]*V[i*4+k];M[i*4+j]=s}
 return{M,e,F,R,U,tan:[tx,ty],ox,oy}}
const lvl=(l,q)=>{const p=Math.max(0,Math.min(1,q))*20,i=Math.min(19,Math.floor(p));return l.lv[i]+(l.lv[i+1]-l.lv[i])*(p-i)};
const lights=prog(`
attribute vec4 a0;uniform mat4 uM;uniform float uDensity,uPx;
varying float vOn;
void main(){
  gl_Position=uM*vec4(a0.xyz,1.);
  vOn=1.-smoothstep(uDensity-.02,uDensity+.02,a0.w);
  gl_PointSize=clamp(uPx/gl_Position.w,2.,18.);
}`,`
varying float vOn;
void main(){
  float r=length(gl_PointCoord-.5)*2.;
  gl_FragColor=vec4(mix(vec3(1.,.57,.18),vec3(1.,.96,.68),1.-smoothstep(.02,.4,r)),
                     vOn*(.68*exp(-r*r*3.8)+.76*exp(-r*r*38.)));
}`);
function settlement(g){
  const points=[];
  for (const [cx,cz] of [[-2.09,-.95],[-2.11,-1.18],[-2.95,-.86],[-2.99,-1.38],[-1.94,-1.4]]){
    for(let j=0;j<5;j++)for(let i=0;i<9;i++){
      if(rnd()<.33)continue;
      const x=cx+i*.033+j*.009, z=cz+j*.031-i*.012;
      const h=g.hAt(x,z);
      if(h<255)points.push(x,h*g.ex+.018,z,rnd());
    }
  }
  return {b:vbo(new Float32Array(points)),n:points.length/4};
}
const HUM=[.012,.155,.215],EH=[.28,.88,1.25],EM=[.85,.51,1.4];
function use(P,g,C,s){gl.useProgram(P.p);const u=P.u,r=s.rain||0,isl=g.isl,lerp=(a,b)=>a.map((v,i)=>v+(b[i]-v)*r);if(u.uM)gl.uniformMatrix4fv(u.uM,false,C.M);
 u.uEye&&gl.uniform3fv(u.uEye,C.e);u.uSun&&gl.uniform3fv(u.uSun,g.sun);u.uSunC&&gl.uniform3fv(u.uSunC,lerp([1.94,1.27,.70],[.50,.54,.58]).map(v=>v*(s.light??1)));
 u.uSkyT&&gl.uniform3fv(u.uSkyT,lerp([.035,.12,.25],[.085,.13,.18]).map(v=>v*(s.light??1)));u.uSkyH&&gl.uniform3fv(u.uSkyH,lerp([.24,.33,.40],[.20,.255,.30]).map(v=>v*(s.light??1)));
 u.uDry&&gl.uniform1f(u.uDry,s.dry??1);
 u.uT&&gl.uniform1f(u.uT,s.t);u.uRain&&gl.uniform1f(u.uRain,r);u.uFog&&gl.uniform1f(u.uFog,(isl?.36:.34)/s.cam.d*(1+r*.28)*(s.fog??1));u.uMist&&gl.uniform1f(u.uMist,isl?.16:2.2);u.uMistY&&gl.uniform1f(u.uMistY,isl?.3:(g.lakes[0].full+10)*g.ex);u.uEx&&gl.uniform1f(u.uEx,g.ex);u.uExt&&gl.uniform4f(u.uExt,g.W*g.cx/2,g.H*g.cz/2,g.W*g.cx*.12,isl?0:1)}
function bindGrid(g,b){gl.bindBuffer(gl.ARRAY_BUFFER,b||g.v);for(let i=0;i<3;i++){gl.enableVertexAttribArray(i);gl.vertexAttribPointer(i,4,gl.FLOAT,false,48,i*16)}}
const off=(...a)=>a.forEach(i=>gl.disableVertexAttribArray(i));
function world(g,C,s,w){ // 畫一個世界。w = 這一邊的水位和流量
 const tint=HUM;
 off(1,2);gl.bindBuffer(gl.ARRAY_BUFFER,quad);gl.enableVertexAttribArray(0);gl.vertexAttribPointer(0,4,gl.FLOAT,false,0,0);use(skyP,g,C,s);gl.uniform3fv(skyP.u.uF,C.F.map((v,i)=>v+C.R[i]*C.ox*C.tan[0]*-1+C.U[i]*C.oy*C.tan[1]*-1));gl.uniform3fv(skyP.u.uR,C.R);gl.uniform3fv(skyP.u.uU,C.U);gl.uniform2fv(skyP.u.uTan,C.tan);gl.depthMask(false);gl.drawArrays(gl.TRIANGLE_STRIP,0,4);gl.depthMask(true);
 bindGrid(g);gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER,g.i);use(terrain,g,C,s);let u=terrain.u;
 const lv=g.lakes.map((l,i)=>lvl(l,w.fill[i]));gl.uniform1f(u.uPast,w.reference!=null&&!g.isl?lvl(g.lakes[0],w.reference):-5000);
 gl.uniform4f(u.uLv,lv[0]||0,lv[1]||0,0,0);gl.uniform4f(u.uFull,g.lakes[0]?g.lakes[0].full:0,g.lakes[1]?g.lakes[1].full:0,0,0);
 gl.uniform3f(u.uFlow,w.in||0,w.out||0,w.chan||0);gl.uniform3fv(u.uTint??null,tint);gl.uniform3fv(u.uChanT??null,(w.example?EM:EH).map(v=>v*.45));gl.uniform1f(u.uIsl??null,g.isl?1:0);gl.uniform1f(u.uRise,s.rise??1);
 gl.drawElements(gl.TRIANGLES,g.n,gl.UNSIGNED_INT,0);
 use(water,g,C,s);u=water.u;gl.uniform1f(u.uFoam??null,.75);
 if(g.isl){gl.uniform3f(u.uTint??null,.02,.12,.17);gl.uniform1f(u.uSea??null,1);gl.uniform1f(u.uLevel,0);gl.drawElements(gl.TRIANGLES,g.n,gl.UNSIGNED_INT,0);bindGrid(g,g.sk);gl.uniform1f(u.uLevel,-40);gl.drawArrays(gl.TRIANGLE_STRIP,0,4)}
 else if(w.fill[0]>0){gl.uniform3fv(u.uTint??null,tint);gl.uniform3fv(u.uEdge,w.role==='ai'?EM:w.role==='you'?[1.42,.87,.24]:w.role==='rule'?[.92,.94,.95]:EH);gl.uniform1f(u.uFoam??null,.92);gl.uniform1f(u.uSea??null,0);g.lakes.forEach((l,i)=>{gl.uniform1f(u.uLevel,lv[i]);gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER,l.i);gl.drawElements(gl.TRIANGLES,l.n,gl.UNSIGNED_INT,0)})}
 off(2);
 const geo=(m,P)=>{gl.bindBuffer(gl.ARRAY_BUFFER,m.b);for(let i=0;i<2;i++){gl.enableVertexAttribArray(i);gl.vertexAttribPointer(i,4,gl.FLOAT,false,32,i*16)}use(P,g,C,s)};
 if(!g.isl){ // 壩和放水
  const a=g.p(g.D.lip),b=g.p(g.D.toe),dx=b[0]-a[0],dz=b[1]-a[1],L=Math.hypot(dx,dz),ux=dx/L,uz=dz/L,top=g.lakes[0].full+7,bot=g.hAt(b[0],b[1])-6,k=1;geo(box,solid);u=solid.u;
  gl.uniform3f(u.uC,.34,.29,.216);gl.uniform1f(u.uGlow,0);gl.uniform1f(u.uA,1);gl.uniform2f(u.uDir,ux,uz);
  gl.uniform3f(u.uO,a[0]+ux*L*.32,bot*g.ex,a[1]+uz*L*.32);gl.uniform3f(u.uS,.065*k,(top-bot)*g.ex,.324*k);gl.drawArrays(gl.TRIANGLES,0,box.n);
  gl.uniform3f(u.uC,.80,.78,.72);gl.uniform3f(u.uO,a[0]+ux*L*.32,top*g.ex,a[1]+uz*L*.32);gl.uniform3f(u.uS,.08*k,.018,.337*k);gl.drawArrays(gl.TRIANGLES,0,box.n);
  // Parapet, stepped piers and sluices along the visible downstream face.
  for(let i=-3;i<=3;i++){
    const q=i*.073;
    gl.uniform3f(u.uC,.51,.434,.324);
    gl.uniform3f(u.uO,a[0]+ux*L*.32-uz*q,bot*g.ex,a[1]+uz*L*.32+ux*q);
    gl.uniform3f(u.uS,.086,(top-bot)*g.ex+.021,.009);
    gl.drawArrays(gl.TRIANGLES,0,box.n);
  }
  const level=bot*g.ex,height=(top-bot)*g.ex,face=L*.32
  // The overlay follows the actual jet origin even when the visitor rotates the valley.
  if(s.shot==='minds')C.outlet=[a[0]+ux*L*.54,level+height*.6,a[1]+uz*L*.54]
  const lift=w.out>0?Math.min(1,.26+.86*w.out):0
  // These small illustrative panels share the dam's local basis. The open
  // portion, outlet and starting point of the spray move together.
  const panel=(across,z,y,halfDepth,rise,halfWidth,colour)=>{
    gl.uniform3fv(u.uC,colour)
    gl.uniform3f(u.uO,a[0]+ux*z-uz*across,y,a[1]+uz*z+ux*across)
    gl.uniform3f(u.uS,halfDepth,rise,halfWidth)
    gl.drawArrays(gl.TRIANGLES,0,box.n)
  }
  const outlet=level+.37*height, liftHeight=height*.27*lift
  const panels=[-.1095,-.0365,.0365]
  if(s.shot==='gate'){
    for(const q of panels){
      panel(q,face+.069,outlet,.004,height*.37,.027,[.042,.06,.069])
      panel(q,face+.076,outlet+liftHeight,.004,height*.36,.026,[.16,.32,.37])
      panel(q,face+.083,outlet+liftHeight,.003,.009,.026,[.95,.69,.30])
      if(liftHeight>0)panel(q,face+.074,outlet,.001,liftHeight,.025,[.25,.60,.64])
    }
    panel(-.0365,face+.072,level+height*.92,.02,.015,.125,[.53,.63,.63])
    panel(0,face-.045,level+height+.02,.006,.009,.33,[.96,.72,.32])
  }
  if(w.out>0){
    gl.enable(gl.BLEND);gl.blendFunc(gl.SRC_ALPHA,gl.ONE_MINUS_SRC_ALPHA)
    gl.depthMask(false);off(1)
    const outlets=s.shot==='gate'?panels:[0]
    if(s.shot==='gate'){
      gl.bindBuffer(gl.ARRAY_BUFFER,fallB)
      gl.vertexAttribPointer(0,2,gl.FLOAT,false,0,0)
      gl.useProgram(fall.p);u=fall.u
      gl.uniformMatrix4fv(u.uM,false,C.M)
      gl.uniform2f(u.uDir,ux,uz);gl.uniform1f(u.uPow,lift)
      for(const q of outlets){
        const z=face+.083
        gl.uniform3f(u.uO,a[0]+ux*z-uz*q,outlet+liftHeight*.69,a[1]+uz*z+ux*q)
        gl.uniform3f(u.uEnd,b[0]+ux*.134-uz*q,level+.008,b[1]+uz*.134+ux*q)
        gl.uniform1f(u.uT2,s.t+q*9)
        gl.drawArrays(gl.TRIANGLE_STRIP,0,50)
      }
    }
    gl.bindBuffer(gl.ARRAY_BUFFER,jetB)
    gl.vertexAttribPointer(0,4,gl.FLOAT,false,0,0);gl.useProgram(jet.p);u=jet.u
    gl.uniformMatrix4fv(u.uM,false,C.M)
    gl.uniform2f(u.uDir,ux,uz);gl.uniform1f(u.uPow,.12+.53*w.out)
    gl.uniform1f(u.uPx,s.hpx*(s.shot==='gate'?.060:.19));gl.uniform3fv(u.uC,tint)
    const count=Math.round(NJ*Math.min(1,.25+w.out)/outlets.length)
    for(const q of outlets){
      const z=s.shot==='gate'?face+.142:L*.54
      const y=s.shot==='gate'?outlet+liftHeight*.42:level+height*.6
      gl.uniform3f(u.uO,a[0]+ux*z-uz*q,y,a[1]+uz*z+ux*q)
      gl.uniform1f(u.uT2,s.t+q*3)
      gl.drawArrays(gl.POINTS,0,count)
    }
    gl.depthMask(true);gl.disable(gl.BLEND)
  }
 }
  if(!g.isl&&w.supply>0){
    const city=g.city ||= settlement(g);
    gl.enable(gl.BLEND);
    gl.blendFunc(gl.SRC_ALPHA,gl.ONE);
    gl.depthMask(false);
    off(1,2);
    gl.bindBuffer(gl.ARRAY_BUFFER,city.b);
    gl.vertexAttribPointer(0,4,gl.FLOAT,false,0,0);
    gl.useProgram(lights.p);
    u=lights.u;
    gl.uniformMatrix4fv(u.uM,false,C.M);
    gl.uniform1f(u.uDensity,w.supply);
    gl.uniform1f(u.uPx,s.hpx*.058);
    gl.drawArrays(gl.POINTS,0,city.n);
    gl.depthMask(true);
    gl.disable(gl.BLEND);
  }
}
/* s: {id,cam,t,rain,split,A,B,...}  split=0..1 是中線位置，左邊畫 A，右邊畫 B */
function frame(s){const g=load(s.id),W=gl.drawingBufferWidth,H=gl.drawingBufferHeight,tw=s.twin&&s.B&&!s.Q,C=cam(s.cam,(tw?W/2:W)/H);s.hpx=s.Q?H/2:H;gl.viewport(0,0,W,H);gl.enable(gl.DEPTH_TEST);gl.depthFunc(gl.LEQUAL);gl.disable(gl.CULL_FACE);gl.disable(gl.SCISSOR_TEST);gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT);
 if(s.Q){const w=W>>1,h=H>>1,r0=s.rain;s.Q.forEach((q,i)=>{gl.viewport(i%2?w:0,i<2?h:0,i%2?W-w:w,i<2?H-h:h);s.rain=q.rain??r0;world(g,C,s,q)});s.rain=r0;return C} // 四個完整畫面，同一個鏡頭
 if(tw){const h=W>>1;gl.viewport(0,0,h,H);world(g,C,s,s.A);gl.viewport(h,0,W-h,H);world(g,C,s,s.B);return C} // 兩個完整畫面並排
 const x=Math.round((s.split??1)*W);if(s.B&&x<W){gl.enable(gl.SCISSOR_TEST);gl.scissor(0,0,x,H);if(x>0)world(g,C,s,s.A);gl.scissor(x,0,W-x,H);world(g,C,s,s.B);gl.disable(gl.SCISSOR_TEST)}else world(g,C,s,s.A);
 return C}
const project=(C,p)=>{const m=C.M,w=m[3]*p[0]+m[7]*p[1]+m[11]*p[2]+m[15];return w<=0?null:[(m[0]*p[0]+m[4]*p[1]+m[8]*p[2]+m[12])/w*.5+.5,.5-(m[1]*p[0]+m[5]*p[1]+m[9]*p[2]+m[13])/w*.5]};
function dispose(){
  for(const b of resources)gl.deleteBuffer(b);
  for(const p of programs)gl.deleteProgram(p);
  programs.length=resources.length=0;
  for(const key of Object.keys(G))delete G[key];
}
return{gl,load,frame,project,lvl,dispose}}
