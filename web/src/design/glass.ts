// 과정 표지의 매듭과 꼬인 고리. 앞면과 뒷면을 따로 그려 유리의 반사를 겹친다.
export function cover(c: HTMLCanvasElement, index: number) {
  const gl = c.getContext("webgl", {
    alpha: true,
    antialias: true,
    premultipliedAlpha: true,
  });
  if (!gl) {
    return;
  }
  const program = gl.createProgram()!;
  const shader = (kind: number, src: string) => {
    const s = gl.createShader(kind)!;
    gl.shaderSource(s, src);
    gl.compileShader(s);
    if (!gl.getShaderParameter(s, gl.COMPILE_STATUS))
      throw Error(gl.getShaderInfoLog(s) ?? 'WebGL');
    gl.attachShader(program, s);
    gl.deleteShader(s);
  }
  shader(
    gl.VERTEX_SHADER,
    `
 attribute vec3 pos,norm;
 uniform float angle,kind;
 varying vec3 N,P;
 vec3 rot(vec3 p){
 float a=angle,b=.14*sin(a*2.)+.06;
 p.xz=mat2(cos(a),sin(a),-sin(a),cos(a))*p.xz;
 p.yz=mat2(cos(b),sin(b),-sin(b),cos(b))*p.yz;
 float r=.24*sin(angle*1.5);
 p.xy=mat2(cos(r),sin(r),-sin(r),cos(r))*p.xy;
 return p;
 }
 void main(){
 P=rot(pos);N=rot(norm);
 gl_Position=vec4(P.x/624.,-P.y/480.,-P.z/800.,1.-P.z/3600.);
 }`,
  );
  shader(
    gl.FRAGMENT_SHADER,
    `
 precision highp float;
 varying vec3 N,P;
 uniform float kind,night;
 float band(float x,float width){return exp(-abs(x)/width);}
 void main(){
 vec3 v=normalize(vec3(0.,0.,3600.)-P);
 vec3 n=normalize(N);if(dot(n,v)<0.)n=-n;
 vec3 r=reflect(-v,n);
 vec3 refr=refract(-v,n,.67);
 float edge=pow(1.-max(0.,dot(n,v)),2.45);
 vec3 cool=mix(vec3(.085,.21,.86),vec3(.29,.89,1.),.5+.5*sin(4.*r.x+refr.y*5.+.004*P.y));
 vec3 warm=mix(vec3(.97,.23,.037),vec3(1.,.83,.39),.5+.5*sin(4.*r.y-refr.x*4.+P.x*.004));
 vec3 dye=mix(cool,warm,kind);
 float a=r.y+.34*r.x+.08*r.z;
 float b=r.x-.27*r.y+.2*r.z;
 float gleam=band(a+.57,.032)+.65*band(a+.48,.009)+.84*band(b-.79,.035)+.45*band(b+.72,.016);
 float soft=band(a+.55,.21)+.68*band(b-.8,.18)+.4*band(a-.88,.1);
 float caustic=band(sin(10.*refr.y+3.*r.x+.004*P.x),.17);
 float depth=clamp(.55+P.z*.0013,.18,1.);
 float strength=.32+.21*night+.47*depth;
 vec3 color=dye*strength*(.53+.49*soft+.3*caustic)+soft*.18;
 color+=vec3(1.,.98,.96)*(gleam*1.08+edge*.75);
 color+=dye*edge*.52;
 float opacity=clamp(.23+.14*night+.22*soft+.69*edge+.17*caustic+gleam,.22,.99);
 gl_FragColor=vec4(color,opacity);
 }`,
  );
  gl.linkProgram(program);
  if (!gl.getProgramParameter(program, gl.LINK_STATUS)) return;
  gl.useProgram(program);
  const { sin, cos, PI } = Math,
    N = 192,
    M = 48,
    verts: number[] = [],
    indices: number[] = [];
  const unit = (p: number[]) => {
    const m = Math.hypot(...p);
    return p.map((x) => x / m);
  };
  const cross = (a: number[], b: number[]) => [
    a[1] * b[2] - a[2] * b[1],
    a[2] * b[0] - a[0] * b[2],
    a[0] * b[1] - a[1] * b[0],
  ];
  function path(t: number) {
    const a = index ? 2.65 : 2.25,
      x = index ? 310 * cos(t) : 143 * (sin(t) + 2 * sin(2 * t)),
      y = index ? 235 * sin(t) : 127 * (cos(t) - 2 * cos(2 * t)),
      z = index ? 125 * sin(2 * t) : 155 * sin(3 * t);
    return [
      x * cos(a) - y * sin(a),
      0.78 * (x * sin(a) + y * cos(a)) - 0.625 * z,
      0.625 * (x * sin(a) + y * cos(a)) + 0.78 * z,
    ];
  }
  function pt(t: number, a: number) {
    const p = path(t),
      D = unit(path(t + 0.0001).map((x, j) => x - p[j])),
      A = unit([D[1], -D[0], 0]),
      B = cross(D, A);
    const u = a + (index ? t * 1.5 : 0),
      radius = index ? 96 / Math.pow(cos(a) ** 6 + sin(a) ** 6, 1 / 6) : 83;
    return p.map((x, k) => x + radius * (A[k] * cos(u) + B[k] * sin(u)));
  }
  for (let i = 0; i <= N; i++)
    for (let j = 0; j <= M; j++) {
      const t = (i / N) * 2 * PI,
        a = (j / M) * 2 * PI,
        p = pt(t, a),
        dt = pt(t + 0.0001, a).map((x, k) => x - p[k]),
        da = pt(t, a + 0.0001).map((x, k) => x - p[k]);
      verts.push(...p, ...unit(cross(da, dt)));
      if (i < N && j < M) {
        const k = i * (M + 1) + j;
        indices.push(k, k + 1, k + M + 1, k + 1, k + M + 2, k + M + 1);
      }
    }
  c.width = 1040;
  c.height = 800;
  gl.viewport(0, 0, c.width, c.height);
  const vb = gl.createBuffer();
  gl.bindBuffer(gl.ARRAY_BUFFER, vb);
  gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(verts), gl.STATIC_DRAW);
  for (const [i, name] of ["pos", "norm"].entries()) {
    const loc = gl.getAttribLocation(program, name);
    gl.enableVertexAttribArray(loc);
    gl.vertexAttribPointer(loc, 3, gl.FLOAT, false, 24, i * 12);
  }
  const ib = gl.createBuffer();
  gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, ib);
  gl.bufferData(
    gl.ELEMENT_ARRAY_BUFFER,
    new Uint16Array(indices),
    gl.STATIC_DRAW,
  );
  const angle = gl.getUniformLocation(program, "angle"),
    night = gl.getUniformLocation(program, "night");
  gl.uniform1f(gl.getUniformLocation(program, "kind"), index);
  gl.enable(gl.DEPTH_TEST);
  gl.enable(gl.CULL_FACE);
  gl.enable(gl.BLEND);
  gl.blendFuncSeparate(
    gl.SRC_ALPHA,
    gl.ONE_MINUS_SRC_ALPHA,
    gl.ONE,
    gl.ONE_MINUS_SRC_ALPHA,
  );

  let phase = 0.04,
    dark = false;
  return {
    draw(dt: number) {
      if (!dt) dark = getComputedStyle(c).colorScheme === "dark";
      phase += dt * (index ? -0.099 : 0.115);
      gl.uniform1f(angle, phase);
      gl.uniform1f(night, dark ? 1 : 0);
      gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
      for (const side of [gl.FRONT, gl.BACK]) {
        gl.cullFace(side);
        gl.drawElements(gl.TRIANGLES, indices.length, gl.UNSIGNED_SHORT, 0);
      }
    },
    dispose() {
      gl.deleteBuffer(vb);
      gl.deleteBuffer(ib);
      gl.deleteProgram(program);
    },
  };
}
