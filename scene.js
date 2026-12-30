// Title screen: a skystone inside a gate of ice blocks, with set badges frozen in drifting shards.
// Drag to look around, scroll or drag up and down between the sky, the gate and the cavern.
// Exposes window.Title = {show, hide, go}. If WebGL is missing it stays undefined and the flat ring is used.
{
const home = document.getElementById('home'), canvas = document.getElementById('scene');
const calm = matchMedia('(prefers-reduced-motion:reduce)').matches;
let R = null;
try { R = new THREE.WebGLRenderer({canvas, antialias: true, powerPreference: 'high-performance'}); } catch (e) { console.warn('3D title screen off:', e.message); }
if (R) {
THREE.ColorManagement.enabled = false;
const V3 = (x, y, z) => new THREE.Vector3(x, y, z), C = h => { const c = new THREE.Color(); c.setHex(h, THREE.LinearSRGBColorSpace); return c; };
const rnd = (s => () => (s = (s * 16807) % 2147483647) / 2147483647)(77);
const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x)), smooth = (a, b, x) => { x = clamp((x - a) / (b - a)); return x * x * (3 - 2 * x); };
const S = new THREE.Scene(), cam = new THREE.PerspectiveCamera(38, 1, .1, 300);
const U = {uT: {value: 0}, uGlow: {value: 1}, uFog: {value: C(0x0c2463)}};
const HEART = V3(0, 4.3, 0), STEP = 28.3, DEEP = V3(0, 4.3 - STEP, 0), HIGH = 4.3 + STEP; // three places, one above the other

const NOISE = `
float h3(vec3 p){p=fract(p*.3183+.1);p*=17.;return fract(p.x*p.y*p.z*(p.x+p.y+p.z));}
float n3(vec3 x){vec3 i=floor(x),f=fract(x);f=f*f*(3.-2.*f);
return mix(mix(mix(h3(i),h3(i+vec3(1,0,0)),f.x),mix(h3(i+vec3(0,1,0)),h3(i+vec3(1,1,0)),f.x),f.y),mix(mix(h3(i+vec3(0,0,1)),h3(i+vec3(1,0,1)),f.x),mix(h3(i+vec3(0,1,1)),h3(i+vec3(1,1,1)),f.x),f.y),f.z);}
float fbm(vec3 p){return n3(p)*.55+n3(p*2.1)*.28+n3(p*4.3)*.17;}`;
const FOG = `vec3 fog(vec3 c,vec3 w){float d=distance(w,cameraPosition);return mix(c,uFog,smoothstep(24.,105.,d));}`;

// Ice: flat facets, frosted veins that shift with the view, bright edges, lit by the crystal
const ice = o => new THREE.ShaderMaterial({
  uniforms: {...U, uDeep: {value: C(o.deep)}, uMid: {value: C(o.mid)}, uRim: {value: C(o.rim)}, uA: {value: o.a ?? 1}, uSelf: {value: o.self ?? 0}, uScale: {value: o.scale ?? 1}, uL: {value: o.at ?? HEART}, uSp: {value: o.shine ?? 1}},
  side: o.side ?? THREE.FrontSide,
  transparent: (o.a ?? 1) < 1, depthWrite: (o.a ?? 1) === 1,
  vertexShader: `varying vec3 vW,vO;void main(){vO=position;vec4 p=vec4(position,1.);
#ifdef USE_INSTANCING
p=instanceMatrix*p;vO+=instanceMatrix[3].xyz;
#endif
vec4 w=modelMatrix*p;vW=w.xyz;gl_Position=projectionMatrix*viewMatrix*w;}`,
  fragmentShader: `uniform float uT,uGlow,uA,uSelf,uScale,uSp;uniform vec3 uFog,uDeep,uMid,uRim,uL;varying vec3 vW,vO;${NOISE}${FOG}
void main(){vec3 N=normalize(cross(dFdx(vW),dFdy(vW))),V=normalize(cameraPosition-vW);if(dot(N,V)<0.)N=-N;
float f=pow(1.-abs(dot(N,V)),2.4);
vec3 q=vO*uScale;float a=fbm(q*1.6-V*.5),b=fbm(q*3.4-V*1.1+7.);
float vein=smoothstep(.06,.0,abs(a-.5))*.7+smoothstep(.035,.0,abs(b-.52))*.45;
float moon=max(dot(N,normalize(vec3(-.5,.75,.45))),0.);
vec3 L=uL-vW;float ld=length(L);float lit=(max(dot(N,L/ld),0.)*.8+.35)*uGlow*9./(6.+ld*ld);
vec3 H=normalize(normalize(vec3(-.5,.75,.45))+V);float sp=pow(max(dot(N,H),0.),70.)*uSp;
vec3 c=mix(uDeep,uMid,a*.75+moon*.45);c+=uRim*(f*.8+vein*.28+sp*.9)+vec3(.25,.62,1.)*lit*.85;
c+=uSelf*uGlow*(vec3(.10,.30,.95)*(.55+.45*b)+vec3(.55,.75,1.)*pow(a,3.)*1.2);
gl_FragColor=vec4(fog(c,vW),clamp(uA+f*.55+sp,0.,1.));}`});

// Sky with stars and a slow aurora
S.add(new THREE.Mesh(new THREE.SphereGeometry(200, 32, 20), new THREE.ShaderMaterial({side: THREE.BackSide, depthWrite: false, uniforms: U,
  vertexShader: `varying vec3 vP;void main(){vP=normalize(position);gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}`,
  fragmentShader: `uniform float uT;uniform vec3 uFog;varying vec3 vP;${NOISE}
void main(){float y=vP.y;vec3 c=mix(uFog,vec3(.012,.03,.10),smoothstep(-.02,.42,y));
float s=n3(vP*230.);c+=smoothstep(.93,1.,s)*smoothstep(.08,.3,y)*vec3(.8,.92,1.);
float w=vP.x*3.+n3(vec3(vP.x*4.,uT*.05,2.))*1.6;float band=smoothstep(.13,.0,abs(y-.25-.05*sin(w+uT*.09)));
c+=band*(.35+.65*n3(vec3(vP.x*26.,y*3.-uT*.1,uT*.07)))*vec3(.10,.50,.85);gl_FragColor=vec4(c,1.);}`})));

// Snow field rising into mountains
const hash = (x, y) => { const s = Math.sin(x * 127.1 + y * 311.7) * 43758.5453; return s - Math.floor(s); };
const n2 = (x, y) => { const i = Math.floor(x), j = Math.floor(y), a = smooth(0, 1, x - i), b = smooth(0, 1, y - j); return (hash(i, j) * (1 - a) + hash(i + 1, j) * a) * (1 - b) + (hash(i, j + 1) * (1 - a) + hash(i + 1, j + 1) * a) * b; };
const ground = (x, z) => {
  const r = Math.hypot(x, z), ridge = o => 1 - Math.abs(n2(x * o + 40, z * o + 9) * 2 - 1);
  const peak = Math.pow(ridge(.045), 2) * 10 + ridge(.11) * 3.2 + ridge(.27) * 1.5;
  return n2(x * .22, z * .22) * .9 - .55 + n2(x * .8, z * .8) * .14 + peak * smooth(15, 66, r) * (1 - .93 * smooth(-6, 12, z));
};
const g = new THREE.PlaneGeometry(190, 150, 230, 190).rotateX(-Math.PI / 2).translate(0, 0, -32), gp = g.attributes.position;
for (let i = 0; i < gp.count; i++) gp.setY(i, ground(gp.getX(i), gp.getZ(i)));
g.computeVertexNormals();
const field = new THREE.Mesh(g, new THREE.ShaderMaterial({uniforms: U,
  vertexShader: `varying vec3 vW,vN;void main(){vN=normal;vW=position;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}`,
  fragmentShader: `uniform float uT,uGlow;uniform vec3 uFog;varying vec3 vW,vN;${NOISE}${FOG}
void main(){vec3 N=normalize(vN+(.5-vec3(n3(vW*vec3(1.1,1.,2.6)),.5,n3(vW*vec3(1.1,1.,2.6)+9.)))*.16);float m=max(dot(N,normalize(vec3(-.6,.55,.35))),0.);
float rock=smoothstep(.78,.6,vN.y)*smoothstep(2.,5.,vW.y);vec3 snow=mix(vec3(.02,.055,.19),vec3(.42,.62,.98),m*m*m*.95+.01);
vec3 c=mix(snow,vec3(.03,.06,.17)+m*vec3(.10,.17,.33),rock*.85);
vec3 L=vec3(0.,4.3,0.)-vW;float d=length(L);c+=vec3(.14,.52,1.)*uGlow*(max(dot(N,L/d),0.)*.9+.12)*34./(16.+d*d);
c+=step(.965,n3(vW*34.))*pow(max(sin(uT*1.4+n3(vW*9.)*40.),0.),6.)*.55*smoothstep(26.,6.,distance(vW,cameraPosition));
gl_FragColor=vec4(fog(c,vW),1.);}`}));

S.add(field);

// Gate of ice blocks: two rings, a few blocks broken loose at the upper right
const block = new THREE.BoxGeometry(1, 1, 1, 2, 2, 2), bp = block.attributes.position;
const jit = {};
for (let i = 0; i < bp.count; i++) { const k = [bp.getX(i), bp.getY(i), bp.getZ(i)].join(); const j = jit[k] ??= [rnd(), rnd(), rnd()].map(v => (v - .5) * .13); bp.setXYZ(i, bp.getX(i) + j[0], bp.getY(i) + j[1], bp.getZ(i) + j[2]); }
const blocks = [];
for (const [n, r, w, h, d] of [[22, 4.35, 1.17, .92, 1.5], [26, 5.3, 1.2, .8, 1.05]])
  for (let i = 0; i < n; i++) { const a = (i + (r > 5 ? .5 : 0)) / n * Math.PI * 2, gap = Math.exp(-Math.pow((a - .95) / .36, 2)); blocks.push({a, r, w, h, d, loose: gap * (.5 + rnd()), s: rnd() * 6.3, k: .93 + rnd() * .1}); }
const gate = new THREE.InstancedMesh(block, ice({deep: 0x0d2a6b, mid: 0x5b8ce0, rim: 0xcfeaff, scale: .8}), blocks.length);
gate.frustumCulled = false; S.add(gate);

// The skystone
const gem = (r, h) => new THREE.LatheGeometry([[0, -h], [r, -h * .32], [r * .92, h * .38], [0, h]].map(p => new THREE.Vector2(...p)), 6);
const heart = new THREE.Mesh(gem(1.12, 2.55), ice({deep: 0x0a2fae, mid: 0x3f8dff, rim: 0xe6f8ff, self: 1, scale: .9})); heart.position.copy(HEART); S.add(heart);
const chips = [...Array(9)].map((_, i) => { const m = new THREE.Mesh(gem(.13 + rnd() * .1, .3 + rnd() * .3), heart.material); m.userData = {a: i / 9 * 6.28, r: 1.9 + rnd() * .9, y: (rnd() - .5) * 3, s: .25 + rnd() * .25}; S.add(m); return m; });
// Shards growing out of the snow at the foot of the gate
const spikeMat = ice({deep: 0x0c2a72, mid: 0x4a80dc, rim: 0xd8f0ff, scale: 1.1, self: .16});
for (let i = 0; i < 26; i++) { const side = i % 2 ? 1 : -1, x = side * (3.6 + rnd() * 5.5), z = -2.5 + rnd() * 5, m = new THREE.Mesh(gem(.16 + rnd() * .3, .7 + rnd() * 1.5), spikeMat); m.position.set(x, ground(x, z) + .15, z); m.rotation.set((rnd() - .5) * .5, rnd() * 3, -side * (.1 + rnd() * .5)); S.add(m); }

// Soft lights
const dot = (() => { const c = document.createElement('canvas'); c.width = c.height = 128; const x = c.getContext('2d'), q = x.createRadialGradient(64, 64, 0, 64, 64, 64); q.addColorStop(0, '#fff'); q.addColorStop(.25, '#ffffff77'); q.addColorStop(.6, '#ffffff18'); q.addColorStop(1, '#fff0'); x.fillStyle = q; x.fillRect(0, 0, 128, 128); return new THREE.CanvasTexture(c); })();
const halo = (hex, s, sy = s, o = 1) => { const m = new THREE.Sprite(new THREE.SpriteMaterial({map: dot, color: hex, blending: THREE.AdditiveBlending, depthWrite: false, transparent: true, opacity: o})); m.scale.set(s, sy, 1); m.position.copy(HEART); S.add(m); return m; };
const glow = halo(0x2f7bff, 15, 15, .55), core = halo(0x9fe0ff, 5.5, 7.5, .5), beam = halo(0x3f9cff, 1.7, 62, .5);
[glow, core, beam].forEach(x => x.renderOrder = 1);

// Set badges in shards
const loader = new THREE.TextureLoader(), shardMat = ice({deep: 0x0f2f7c, mid: 0x4c86ea, rim: 0xd9f3ff, a: .3, self: .25, scale: 1.4});
const names = window.SETS || [];
const shards = names.map((n, i) => {
  const o = new THREE.Group(), t = loader.load(`icons/set${n.toLowerCase()}.png`);
  const body = new THREE.Mesh(new THREE.IcosahedronGeometry(.72, 0), shardMat); body.scale.set(1, 1.28, .85); body.renderOrder = 2;
  const pic = new THREE.Sprite(new THREE.SpriteMaterial({map: t, transparent: true, depthWrite: false})); pic.scale.set(.86, .86, 1); pic.renderOrder = 3;
  o.add(body, pic); o.userData = {n, body, a: i / names.length * Math.PI * 2, r: 7.3 + (i % 3) * 1.05, y: 2.2 + ((i * 5) % 9) * .72, s: rnd() * 6.3, hot: 0, push: V3(0, 0, 0)}; S.add(o); return o;
});

// Anything that can be pointed at: where it is, what it is called, how it reacts
const spots = shards.map(o => ({name: o.userData.n + ' set', at: o.position, r: 42, o: o.userData}));

// Below: a cavern of ice with the eight stats
const cave = new THREE.Group(); S.add(cave);
const dome = r => 19 * Math.sqrt(Math.max(0, 1 - r * r / 2116));
const wall = new THREE.IcosahedronGeometry(1, 28), wp = wall.attributes.position;
for (let i = 0; i < wp.count; i++) { const x = wp.getX(i), y = wp.getY(i), z = wp.getZ(i), k = .9 + n2(x * 5 + 30 + y * 3, z * 5 + 30 - y * 2) * .16; wp.setXYZ(i, x * 46 * k, y * 19 * k, z * 46 * k); }
const walls = new THREE.Mesh(wall, ice({deep: 0x04102f, mid: 0x173b88, rim: 0x1d4a96, scale: .16, shine: 0, at: DEEP, side: THREE.BackSide})); walls.position.copy(DEEP); cave.add(walls);
const tooth = new THREE.InstancedMesh(gem(1, 3), ice({deep: 0x0a2260, mid: 0x3a70cc, rim: 0xc6e8ff, scale: .7, at: DEEP}), 130); tooth.frustumCulled = false;
{ const m = new THREE.Matrix4(), q = new THREE.Quaternion(), e = new THREE.Euler();
  for (let i = 0; i < 130; i++) { const up = i % 5 < 3 ? 1 : -1, a = rnd() * 6.28, r = 10 + Math.sqrt(rnd()) * 27, k = .35 + rnd() * .9, tall = k * (.8 + rnd() * 1.3); q.setFromEuler(e.set((rnd() - .5) * .3, rnd() * 3, (rnd() - .5) * .3)); tooth.setMatrixAt(i, m.compose(V3(Math.cos(a) * r, DEEP.y + up * dome(r) * .93, Math.sin(a) * r), q, V3(k, tall, k))); } }
cave.add(tooth);
const seed = ice({deep: 0x0a2fae, mid: 0x3f8dff, rim: 0xe6f8ff, self: .8, scale: .6, at: DEEP});
[[0, 0, 1.5, 5.6, 0], [-2.1, .6, .95, 3.7, .42], [2.2, .3, 1, 3.9, -.45], [-.9, 1.7, .75, 2.9, .2], [1.2, 1.9, .7, 2.6, -.25], [-3.6, .2, .6, 2.2, .75], [3.8, -.4, .6, 2.3, -.8], [.3, -2, .8, 3.2, .05]].forEach(([x, z, r, h, tilt]) => { const m = new THREE.Mesh(gem(r, h), seed); m.position.set(x * .85, DEEP.y - 6.6 + h * .42, z); m.scale.setScalar(.78); m.rotation.set(z * .12, x, tilt); cave.add(m); });
const ember = halo(0x2f7bff, 26, 20, .5); ember.position.set(0, DEEP.y - 3, 0); ember.renderOrder = 1;
const stats = [['HP', 'hp'], ['Speed', 'spd'], ['Attack', 'atk'], ['Defense', 'def'], ['Crit chance', 'cr'], ['Crit damage', 'cd'], ['Effectiveness', 'eff'], ['Effect resistance', 'res']].map(([n, f], i) => {
  const o = new THREE.Group(), tx = loader.load(`icons/stat${f}.png`);
  const body = new THREE.Mesh(new THREE.IcosahedronGeometry(1.15, 0), shardMat); body.scale.set(1, 1.3, .9); body.renderOrder = 2;
  const pic = new THREE.Sprite(new THREE.SpriteMaterial({map: tx, transparent: true, depthWrite: false})); pic.scale.set(1.25, 1.25, 1); pic.renderOrder = 3;
  o.add(body, pic); o.userData = {n, body, a: i / 8 * Math.PI * 2, s: rnd() * 6.3, hot: 0}; cave.add(o); spots.push({name: n, at: o.position, r: 56, o: o.userData}); return o;
});

// Above: the six gear slots as constellations, with ice adrift between them
const heaven = new THREE.Group(); S.add(heaven);
const signs = [
  ['Weapon', [[0, 1], [.14, .72], [.14, -.35], [-.14, -.35], [-.14, .72], [0, 1]], [[-.45, -.35], [.45, -.35]], [[0, -.35], [0, -.9]]],
  ['Helmet', [[-.7, -.6], [-.7, .2], [-.4, .75], [0, .95], [.4, .75], [.7, .2], [.7, -.6], [.25, -.6], [.25, 0], [-.25, 0], [-.25, -.6], [-.7, -.6]]],
  ['Armor', [[-.35, .8], [0, .55], [.35, .8], [.8, .55], [.65, .1], [.45, .2], [.5, -.85], [-.5, -.85], [-.45, .2], [-.65, .1], [-.8, .55], [-.35, .8]]],
  ['Necklace', [[-.6, .9], [-.65, .3], [-.35, -.2], [0, -.4], [.35, -.2], [.65, .3], [.6, .9]], [[0, -.4], [.2, -.65], [0, -.95], [-.2, -.65], [0, -.4]]],
  ['Ring', [...Array(9)].map((_, i) => [Math.sin(i * Math.PI / 4) * .6, Math.cos(i * Math.PI / 4) * .6 - .3]), [[-.2, .3], [-.27, .6], [0, .88], [.27, .6], [.2, .3]]],
  ['Boots', [[-.3, .9], [.25, .9], [.2, -.2], [.75, -.5], [.8, -.85], [-.35, -.85], [-.3, .9]]],
].map(([n, ...paths], i) => {
  const o = new THREE.Group(), seg = [], pts = [];
  paths.forEach(q => q.forEach((a, k) => { pts.push(a[0], a[1], 0); if (k) seg.push(...q[k - 1], 0, ...a, 0); }));
  const geo = v => new THREE.BufferGeometry().setAttribute('position', new THREE.Float32BufferAttribute(v, 3));
  const line = new THREE.LineSegments(geo(seg), new THREE.LineBasicMaterial({color: 0x7fd0ff, transparent: true, opacity: .5, blending: THREE.AdditiveBlending, depthWrite: false}));
  const star = new THREE.Points(geo(pts), new THREE.PointsMaterial({map: dot, color: 0xdff4ff, size: 1.3, transparent: true, blending: THREE.AdditiveBlending, depthWrite: false}));
  o.add(line, star); o.userData = {n, line, star, i, hot: 0, s: rnd() * 6.3}; heaven.add(o); spots.push({name: n, at: o.position, r: 80, o: o.userData}); return o;
});
const rocks = [...Array(22)].map((_, i) => { const m = new THREE.Mesh(gem(.25 + rnd() * .8, .5 + rnd() * 1.3), spikeMat); m.userData = {a: rnd() * 6.28, r: 7 + rnd() * 9, y: HIGH - 8 + rnd() * 17, s: rnd() * 6.3}; heaven.add(m); return m; });
const moon = halo(0xcfe9ff, 9, 9, .95), corona = halo(0x3f8cff, 34, 34, .5); moon.position.set(19, HIGH + 9, -46); corona.position.copy(moon.position);

// Falling snow
const N = 1500, sp = new Float32Array(N * 3), sr = new Float32Array(N); for (let i = 0; i < N; i++) { sp.set([rnd() * 44 - 22, rnd() * 20, rnd() * 40 - 16], i * 3); sr[i] = rnd(); }
const sg = new THREE.BufferGeometry(); sg.setAttribute('position', new THREE.BufferAttribute(sp, 3)); sg.setAttribute('r', new THREE.BufferAttribute(sr, 1));
const snow = new THREE.Points(sg, new THREE.ShaderMaterial({transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, uniforms: {...U, uPx: {value: 1}, uB: {value: 0}},
  vertexShader: `attribute float r;uniform float uT,uPx,uB;varying float vA;void main(){vec3 p=position;p.y=mod(p.y-uT*(.35+r*.6)-uB,20.)+uB;p.x+=sin(uT*.4+r*30.)*.9;p.z+=cos(uT*.3+r*50.)*.6;
vec4 m=modelViewMatrix*vec4(p,1.);gl_Position=projectionMatrix*m;gl_PointSize=min((1.+r*2.)*uPx*22./-m.z,9.*uPx);vA=(.25+r*.6)*smoothstep(1.,4.,-m.z);}`,
  fragmentShader: `varying float vA;void main(){float d=length(gl_PointCoord-.5);gl_FragColor=vec4(.75,.9,1.,smoothstep(.5,.05,d)*vA);}`}));
snow.frustumCulled = false; snow.renderOrder = 4; S.add(snow);

// The lens: movement tears the picture into blocks and splits it into a rainbow, with mist between places
const film = new THREE.WebGLRenderTarget(4, 4, {samples: 4}), lens = new THREE.ShaderMaterial({depthTest: false, depthWrite: false,
  uniforms: {uT: U.uT, uS: {value: film.texture}, uRush: {value: 0}, uMist: {value: 0}, uLift: {value: 0}, uDir: {value: 0}, uDive: {value: 0}, uAsp: {value: 1}},
  vertexShader: `varying vec2 v;void main(){v=uv;gl_Position=vec4(position.xy,0.,1.);}`,
  fragmentShader: `uniform sampler2D uS;uniform float uT,uRush,uMist,uLift,uDir,uDive,uAsp;varying vec2 v;${NOISE}
void main(){vec2 q=vec2((v.x-.5)*uAsp,v.y-.5);float a=clamp(uRush+uMist*.55,0.,1.);
float cloud=fbm(vec3(q.x*1.7,q.y*2.4+uLift*7.,uT*.12));
float tear=smoothstep(.62-a*.3,.74-a*.2,cloud+.12*sin(q.x*3.+uT*.4))*a;
vec2 big=floor(vec2(q.x*13.,(q.y+uLift*2.)*17.)),small=floor(vec2(q.x*38.,(q.y+uLift*2.)*46.));float beat=floor(uT*7.);
float b=h3(vec3(big,beat*.37)),s=h3(vec3(small,beat*.71));float hit=max(step(.45,b)*b,step(.74,s)*s*.7)*tear;
vec2 uv=v+vec2((s-.5)*.03,(b-.5)*.17+uDir*.07)*hit;
vec2 spread=vec2(q.x*.35,.9*uDir+q.y*.5)*(uRush*.045+tear*.12+hit*.07)+q*(.0035+uDive*.09);
vec3 c=vec3(0.),w=vec3(0.);float j=h3(vec3(v*917.,uT))*.9;
for(int i=0;i<9;i++){float k=(float(i)+j)/9.;vec3 g=clamp(vec3(1.5-abs(k*4.-3.2),1.5-abs(k*4.-2.),1.5-abs(k*4.-.8)),0.,1.);c+=texture2D(uS,clamp(uv+spread*(k-.5),.001,.999)).rgb*g;w+=g;}
c/=w;
float rim=tear*(1.-tear)*4.*a,ph=cloud*9.+q.y*2.;c+=rim*(.5+.5*cos(6.283*(ph+vec3(0.,.33,.67))))*(.10+.34*dot(c,vec3(.33)));
float m=clamp(uMist*(.62+cloud*1.0),0.,1.);c=mix(c,mix(vec3(.05,.12,.36),vec3(.42,.60,.95),cloud*cloud*1.7+.05*q.y),m*m*(3.-2.*m));
c+=(h3(vec3(v*811.,uT+3.))-.5)*(.014+a*.035);gl_FragColor=vec4(c,1.);}`});
const glassScene = new THREE.Scene(), glassCam = new THREE.Camera(), pane = new THREE.Mesh(new THREE.PlaneGeometry(2, 2), lens); pane.frustumCulled = false; glassScene.add(pane);

// Input and motion
const label = document.getElementById('setname'), flash = document.getElementById('flash');
const mouse = {x: 0, y: 0, px: -1, py: -1}, eye = {x: 0, y: 0};
let rush = 0, fling = 0, spin = 0, spinTo = 0, lift = 0, liftTo = 0, idle = 0, held = null;
let p = 0, leave = null, on = false, last = 0, T = 0, intro = calm ? 1 : 0, slow = 0, frames = 0, ratio = Math.min(devicePixelRatio, 1.75), w = 1, h = 1;
const size = () => { w = home.clientWidth || innerWidth; h = home.clientHeight || innerHeight; R.setPixelRatio(ratio); R.setSize(w, h, false); film.setSize(Math.round(w * ratio), Math.round(h * ratio)); lens.uniforms.uAsp.value = w / h; cam.aspect = w / h; cam.updateProjectionMatrix(); snow.material.uniforms.uPx.value = ratio;
  const tall = w < h; signs.forEach(o => { const i = o.userData.i, c = tall ? i % 2 : i % 3, r = tall ? i >> 1 : i / 3 | 0; if (tall) { o.position.set(c * 7.4 - 3.7, HIGH + 7.4 - r * 6, -5); o.scale.setScalar(2.2); } else { o.position.set((c - 1) * 9.6, HIGH + 4.2 - r * 6, c === 1 ? -7 : -4); o.scale.setScalar(2.35); } }); };
const M = new THREE.Matrix4(), Q = new THREE.Quaternion(), Eu = new THREE.Euler(), A = V3(0, 0, 0), B = V3(0, 0, 0), P = V3(0, 0, 0);
function frame(now) {
  if (!on) return;
  requestAnimationFrame(frame);
  const raw = (now - last) / 1000 || .016, dt = Math.min(raw, .05); last = now; T += calm ? dt * .15 : dt; U.uT.value = T;
  if (++frames > 20 && raw < .5) { slow = slow * .95 + raw * .05; if (slow > .03 && ratio > .7) { ratio = Math.max(.7, ratio * .8); slow = 0; frames = 0; size(); } }
  intro = Math.min(1, intro + dt / 2.6); const inn = 1 - Math.pow(1 - intro, 3);
  // resting between two places slides on to the nearest one
  idle += dt; if (leave) liftTo = spinTo = 0; else if (!held) {
    liftTo = clamp(liftTo + fling * dt, -1, 1); fling *= Math.exp(-dt * 2.6);
    if (idle > 2.5) liftTo += (Math.round(liftTo) - liftTo) * (1 - Math.exp(-dt * .9 * smooth(2.5, 5, idle)));
  }
  const was = lift; lift += (liftTo - lift) * (1 - Math.exp(-dt * (leave ? 5 : 2.3)));
  const speed = dt ? (lift - was) / dt : 0; rush += (Math.min(1, Math.abs(speed) * 2.6 + Math.abs(spinTo - spin) * .35) - rush) * (1 - Math.exp(-dt * 7));
  if (!held && Math.abs(spinTo) > 1.15) spinTo += (Math.sign(spinTo) * 1.15 - spinTo) * (1 - Math.exp(-dt * 6));
  spin += (spinTo - spin) * (1 - Math.exp(-dt * 4.5));
  if (leave && Math.abs(lift) < .06) p += (1 - p) * (1 - Math.exp(-dt * 2.6));
  eye.x += (mouse.x - eye.x) * (1 - Math.exp(-dt * 2.5)); eye.y += (mouse.y - eye.y) * (1 - Math.exp(-dt * 2.5));

  const far = Math.max(21, 5.9 / (.344 * cam.aspect)), z = (far + (1 - inn) * 13) * (1 - p) + 1.3 * p, e = p * p;
  const mid = 1 - clamp(Math.abs(lift)), base = 4.3 + lift * STEP, yaw = spin + eye.x * .11;
  cam.position.set(Math.sin(yaw) * z * (1 - e) + Math.sin(p * Math.PI) * 1.6, base + (1 - inn) * 5 - eye.y * 1.4 * (1 - e) - .5 * (1 - e), Math.cos(yaw) * z);
  if (lift > -.02) cam.position.y = Math.max(cam.position.y, ground(cam.position.x, cam.position.z) + 1);
  A.set(0, base - (1 - e) * (1.1 + 1.25 * mid) + eye.y * -.5, 0); cam.lookAt(A); cam.rotation.z += eye.x * -.012 + (spinTo - spin) * .05;
  const under = -lift; field.visible = under < .32; cave.visible = ember.visible = under > .18; heaven.visible = lift > .15; moon.material.opacity = smooth(.1, .8, lift) * .95; corona.material.opacity = smooth(.1, .9, lift) * .5;
  snow.material.uniforms.uB.value = cam.position.y - 10;
  const bell = (x, c, r) => { x = clamp(1 - Math.abs(x - c) / r); return x * x * (3 - 2 * x); };
  const L = lens.uniforms; L.uMist.value = lift < 0 ? Math.min(1, bell(under, .3, .3) * 1.7) : bell(lift, .5, .42) * .56; // thickest while passing through the ice
  L.uRush.value = calm ? 0 : rush; L.uLift.value = lift; L.uDir.value += (clamp(speed * 4, -1, 1) - L.uDir.value) * (1 - Math.exp(-dt * 6)); L.uDive.value = e;

  U.uGlow.value = 1 + Math.sin(T * 1.3) * .14 + e * 1.6;
  heart.rotation.y = T * .3; heart.position.y = HEART.y + Math.sin(T * .8) * .14;
  glow.material.opacity = .5 + Math.sin(T * 1.3) * .06; core.position.y = heart.position.y;
  chips.forEach(m => { const u = m.userData, a = u.a + T * u.s; m.position.set(Math.cos(a) * u.r, HEART.y + u.y + Math.sin(T + u.a) * .2, Math.sin(a) * u.r); m.rotation.set(a, a * 1.3, 0); });
  blocks.forEach((b, i) => {
    const drift = b.loose * (1.25 + Math.sin(T * .6 + b.s) * .22) + e * 1.5, rr = b.r + Math.sin(T * .7 + b.s) * .035 + drift;
    P.set(Math.cos(b.a) * rr, HEART.y + Math.sin(b.a) * rr, b.loose * Math.sin(b.s) * 1.4);
    Eu.set(b.loose * Math.sin(T * .3 + b.s) * .7, b.loose * Math.cos(T * .25 + b.s) * .7, b.a - Math.PI / 2 + b.loose * .35); Q.setFromEuler(Eu);
    gate.setMatrixAt(i, M.compose(P, Q, B.set(b.w * b.k, b.h * b.k, b.d * b.k)));
  });
  gate.instanceMatrix.needsUpdate = true;

  shards.forEach(o => { const u = o.userData, a = u.a + T * .045; o.position.set(Math.cos(a) * u.r, u.y + Math.sin(T * .6 + u.s) * .25, Math.sin(a) * u.r * .72 - .5); u.body.rotation.set(T * .2 + u.s, T * .27 + u.s, 0); });
  if (cave.visible) stats.forEach(o => { const u = o.userData, a = u.a + T * .06; o.position.set(Math.cos(a) * 9.2, DEEP.y + 1.6 + Math.sin(u.a * 2) * 2 + Math.sin(T * .6 + u.s) * .3, Math.sin(a) * 6.4); u.body.rotation.set(T * .16 + u.s, T * .22 + u.s, 0); o.scale.setScalar(1 + u.hot * .4); });
  if (heaven.visible) {
    signs.forEach(o => { const u = o.userData, k = .75 + .25 * Math.sin(T * 1.1 + u.s); u.line.material.opacity = (.8 + u.hot * .2) * k; u.star.material.size = 1.7 * k + u.hot * 1.2; o.rotation.y = Math.sin(T * .3 + u.s) * .14; });
    rocks.forEach(m => { const u = m.userData, a = u.a + T * .025; m.position.set(Math.cos(a) * u.r, u.y + Math.sin(T * .4 + u.s) * .5, Math.sin(a) * u.r * .7 - 8); m.rotation.set(T * .1 + u.s, T * .14, u.s); });
  }
  let near = null, best = 1;
  if (!held && p < .1) spots.forEach(s => { P.copy(s.at); if (Math.abs(P.y - cam.position.y) > 13) return; P.project(cam); const sx = (P.x * .5 + .5) * w, sy = (.5 - P.y * .5) * h, d = Math.hypot(sx - mouse.px, sy - mouse.py) / s.r; if (d < best && P.z < 1) { best = d; near = {o: s.o, name: s.name, sx, sy: sy + s.r * .9}; } });
  spots.forEach(s => { s.o.hot += ((near && near.o === s.o ? 1 : 0) - s.o.hot) * (1 - Math.exp(-dt * 8)); });
  shards.forEach(o => o.scale.setScalar((1 + o.userData.hot * .45) * (1 - e)));
  label.style.opacity = near ? 1 : 0; if (near) { label.textContent = near.name; label.style.transform = `translate(${clamp(near.sx, 70, w - 70)}px,${near.sy}px) translateX(-50%)`; }

  home.style.setProperty('--fade', clamp(1 - p * 2.6)); home.style.setProperty('--mid', clamp(1 - Math.abs(lift) * 2.6)); flash.style.opacity = smooth(.72, .97, p);
  R.setRenderTarget(film); R.render(S, cam); R.setRenderTarget(null); R.render(glassScene, glassCam);
  if (leave && p > .975) { const f = leave; leave = null; f(); }
}
const go = f => { if (leave) return; if (calm) return f(); leave = f; };
addEventListener('resize', () => on && size());
home.addEventListener('pointermove', e => { mouse.x = e.clientX / w * 2 - 1; mouse.y = e.clientY / h * 2 - 1; if (e.pointerType === 'mouse') { mouse.px = e.clientX; mouse.py = e.clientY; } });
home.addEventListener('pointerleave', () => { mouse.x = mouse.y = 0; mouse.px = mouse.py = -999; });
const PULL = .45; // share of the way to the next place that a full-height drag covers
const nudge = d => { if (leave) return; idle = 0; fling = 0; liftTo = clamp(liftTo + d, -1, 1); };
home.addEventListener('wheel', e => { e.preventDefault(); nudge(-e.deltaY * (e.deltaMode ? .025 : .0008)); spinTo += e.deltaX * .001; }, {passive: false});
home.addEventListener('pointerdown', e => { if (e.button || leave || e.target.closest('a,button')) return; held = {id: e.pointerId, x: e.clientX, y: e.clientY}; home.setPointerCapture(e.pointerId); home.classList.add('held'); });
home.addEventListener('pointermove', e => { if (!held || held.id !== e.pointerId) return; spinTo -= (e.clientX - held.x) / w * 2.6 * (Math.abs(spinTo) > 1.15 ? .3 : 1); nudge((e.clientY - held.y) / h * PULL); const ms = Math.max(1, e.timeStamp - (held.t || e.timeStamp - 16)), k = .35; held.t = e.timeStamp; held.vx = e.clientX - held.x; held.vy = (held.vy || 0) * (1 - k) + (e.clientY - held.y) / h * PULL / ms * 1000 * k; held.x = e.clientX; held.y = e.clientY; });
const drop = () => { if (!held) return; spinTo -= (held.vx || 0) * .006; if (performance.now() - (held.t || 0) < 90) fling = clamp(held.vy || 0, -.35, .35); held = null; idle = 0; home.classList.remove('held'); };
home.addEventListener('pointerup', drop); home.addEventListener('pointercancel', drop);
addEventListener('keydown', e => { if (!on || leave) return; const k = {ArrowUp: 1, ArrowDown: -1}[e.key]; if (k) { e.preventDefault(); liftTo = clamp(liftTo + k * .25, -1, 1); idle = fling = 0; } else if (e.key === 'ArrowLeft') spinTo = Math.max(-1.15, spinTo - .25); else if (e.key === 'ArrowRight') spinTo = Math.min(1.15, spinTo + .25); });
canvas.addEventListener('webglcontextlost', () => { on = false; home.classList.remove('gl'); });

home.classList.add('gl');
window.Title = {
  show() { if (on) return; p = spin = spinTo = lift = liftTo = rush = fling = 0; leave = held = null; home.classList.remove('held'); on = true; last = performance.now(); size(); requestAnimationFrame(frame); },
  hide() { on = false; },
  go,
};
}
}
