import { displayToTexture, type Framing, type SourceGeometry } from './framing';
import type { FrameLook, StaticLook } from './look';

const MAX_KERNEL = 13;
const MAX_WEAR_BOXES = 16;
const MAX_BANDS = 3;

const VERTEX_SHADER = `#version 300 es
in vec2 aPosition;
void main() { gl_Position = vec4(aPosition, 0.0, 1.0); }`;

// Every pass reads and writes pixels by integer position, with row 0 being the top image row;
// the last pass flips once because the canvas framebuffer counts rows from the bottom.
const HEADER = `#version 300 es
precision highp float;
precision highp int;
precision highp sampler2D;
out vec4 outColor;
`;

// BT.601 limited-range YCbCr in 8-bit code values: swscale's default for the CLI's gbrp<->yuv420p
// steps. Working in code values lets the eq/noise/vignette/drawbox stages copy libavfilter's maths.
const COLOR = `
vec3 rgbToYuv(vec3 c) {
  return vec3(
    16.0 + 65.481 * c.r + 128.553 * c.g + 24.966 * c.b,
    128.0 - 37.797 * c.r - 74.203 * c.g + 112.0 * c.b,
    128.0 + 112.0 * c.r - 93.786 * c.g - 18.214 * c.b);
}
vec3 yuvToRgb(vec3 c) {
  float y = 1.164383 * (c.x - 16.0);
  return clamp(vec3(
    y + 1.596027 * (c.z - 128.0),
    y - 0.391762 * (c.y - 128.0) - 0.812968 * (c.z - 128.0),
    y + 2.017232 * (c.y - 128.0)) / 255.0, 0.0, 1.0);
}
vec4 fetchClamped(sampler2D tex, ivec2 p) {
  return texelFetch(tex, clamp(p, ivec2(0), textureSize(tex, 0) - 1), 0);
}
`;

// Scales the source into the overscaled frame, crops the weave window, and places the result.
const FRAME_FRAGMENT = `${HEADER}
uniform sampler2D uSource;
uniform vec2 uWindowOffset;
uniform vec2 uImageSize;
uniform vec3 uTextureRowX;
uniform vec3 uTextureRowY;
void main() {
  vec2 uv = (floor(gl_FragCoord.xy) + 0.5 + uWindowOffset) / uImageSize;
  if (uv.x < 0.0 || uv.y < 0.0 || uv.x >= 1.0 || uv.y >= 1.0) {
    outColor = vec4(0.0, 0.0, 0.0, 1.0);
    return;
  }
  vec3 homogeneous = vec3(uv, 1.0);
  vec2 tc = vec2(dot(uTextureRowX, homogeneous), dot(uTextureRowY, homogeneous));
  outColor = vec4(texture(uSource, tc).rgb, 1.0);
}`;

// vf_unsharp.c: a separable binomial blur (luma on every pixel, chroma on the half-size planes,
// so every second pixel) subtracted with a per-plane amount. Negative amounts soften.
const UNSHARP_H_FRAGMENT = `${HEADER}${COLOR}
uniform sampler2D uFrame;
uniform float uKernel[${MAX_KERNEL}];
uniform int uHalf;
void main() {
  ivec2 p = ivec2(gl_FragCoord.xy);
  float luma = 0.0;
  vec2 chroma = vec2(0.0);
  for (int k = -uHalf; k <= uHalf; k++) {
    float w = uKernel[k + uHalf];
    luma += w * rgbToYuv(fetchClamped(uFrame, p + ivec2(k, 0)).rgb).x;
    chroma += w * rgbToYuv(fetchClamped(uFrame, p + ivec2(2 * k, 0)).rgb).yz;
  }
  outColor = vec4(luma, chroma, 255.0) / 255.0;
}`;

// Second half of the unsharp, then the RGB grade of the CLI: channel mixer and colorbalance
// (vf_colorbalance.c, non-preserve-lightness mode) run in gbrp.
const GRADE_FRAGMENT = `${HEADER}${COLOR}
uniform sampler2D uFrame;
uniform sampler2D uBlurred;
uniform float uKernel[${MAX_KERNEL}];
uniform int uHalf;
uniform float uLumaAmount;
uniform float uChromaAmount;
uniform mat3 uMixer;
uniform vec3 uShadows;
uniform vec3 uMidtones;
uniform vec3 uHighlights;
void main() {
  ivec2 p = ivec2(gl_FragCoord.xy);
  vec3 yuv = rgbToYuv(texelFetch(uFrame, p, 0).rgb);
  float blurredLuma = 0.0;
  vec2 blurredChroma = vec2(0.0);
  for (int k = -uHalf; k <= uHalf; k++) {
    float w = uKernel[k + uHalf];
    blurredLuma += w * fetchClamped(uBlurred, p + ivec2(0, k)).x;
    blurredChroma += w * fetchClamped(uBlurred, p + ivec2(0, 2 * k)).yz;
  }
  yuv.x += uLumaAmount * (yuv.x - blurredLuma * 255.0);
  yuv.yz += uChromaAmount * (yuv.yz - blurredChroma * 255.0);
  vec3 rgb = clamp(uMixer * yuvToRgb(clamp(yuv, 0.0, 255.0)), 0.0, 1.0);

  // vf_colorbalance.c uses max + min as "l" (0 to 2), not the half of it.
  float lightness = max(rgb.r, max(rgb.g, rgb.b)) + min(rgb.r, min(rgb.g, rgb.b));
  const float a = 4.0;
  const float b = 0.333;
  const float scale = 0.7;
  float shadowW = clamp((b - lightness) * a + 0.5, 0.0, 1.0) * scale;
  float midW = clamp((lightness - b) * a + 0.5, 0.0, 1.0)
             * clamp((1.0 - lightness - b) * a + 0.5, 0.0, 1.0) * scale;
  float highW = clamp((lightness + b - 1.0) * a + 0.5, 0.0, 1.0) * scale;
  rgb = clamp(rgb + uShadows * shadowW + uMidtones * midW + uHighlights * highW, 0.0, 1.0);
  outColor = vec4(rgb, 1.0);
}`;

// lutrgb `clip((val - threshold) * gain)` on each full-size pixel, averaged down to half size.
const HALATION_THRESHOLD_FRAGMENT = `${HEADER}
uniform sampler2D uGraded;
uniform vec3 uThreshold;
uniform vec3 uGain;
void main() {
  ivec2 p = ivec2(gl_FragCoord.xy) * 2;
  vec3 sum = vec3(0.0);
  for (int dy = 0; dy < 2; dy++) {
    for (int dx = 0; dx < 2; dx++) {
      vec3 value = texelFetch(uGraded, p + ivec2(dx, dy), 0).rgb * 255.0;
      sum += clamp((value - uThreshold) * uGain, 0.0, 255.0);
    }
  }
  outColor = vec4(sum / (4.0 * 255.0), 1.0);
}`;

// gblur as a true Gaussian; the CLI's sigma is halved because this runs at half size.
const GAUSSIAN_FRAGMENT = `${HEADER}${COLOR}
uniform sampler2D uSource;
uniform ivec2 uDirection;
uniform float uSigma;
uniform int uRadius;
void main() {
  ivec2 p = ivec2(gl_FragCoord.xy);
  vec3 sum = vec3(0.0);
  float total = 0.0;
  for (int i = -uRadius; i <= uRadius; i++) {
    float w = exp(-0.5 * float(i * i) / (uSigma * uSigma));
    sum += w * fetchClamped(uSource, p + i * uDirection).rgb;
    total += w;
  }
  outColor = vec4(sum / total, 1.0);
}`;

// Halation screen blend, then everything the CLI runs on yuv420p: eq, noise, flicker, vignette,
// wear and splice drawbox, and the film-gate overlay. The result goes to the canvas as RGB.
const FINISH_FRAGMENT = `${HEADER}${COLOR}
uniform sampler2D uGraded;
uniform sampler2D uHalation;
uniform float uHalationStrength;
uniform vec4 uEq;          // contrast, brightness, saturation, gamma
uniform vec2 uGrain;       // luma and chroma noise widths in code values
uniform float uFrameIndex;
uniform float uFlicker;    // eq brightness, 0-1 scale
uniform float uVignetteAngle;
uniform float uVignetteMaxDistance;
uniform int uWearCount;
uniform vec4 uWearRect[${MAX_WEAR_BOXES}];
uniform vec4 uWearColor[${MAX_WEAR_BOXES}];   // rgb 0-255, alpha
uniform float uSpliceBrightness;
uniform int uBandCount;
uniform vec4 uBandColor[${MAX_BANDS}];
uniform bool uBorder;
uniform vec4 uGate;        // x0 + radius, x1 - radius, y0 + radius, y1 - radius
uniform vec2 uGateEdge;    // radius - feather / 2, 255 / feather
uniform vec4 uSprocket;
uniform vec2 uSprocketEdge; // radius + feather / 2, feather
uniform vec3 uMatte;
uniform vec3 uSprocketColor;

uint hash(uvec3 v) {
  uint h = v.x * 747796405u + v.y * 2891336453u + v.z * 277803737u + 2891336453u;
  h = ((h >> ((h >> 28u) + 4u)) ^ h) * 277803737u;
  return (h >> 22u) ^ h;
}

// vf_noise.c uniform noise: an integer in [-strength / 2, strength - strength / 2).
float uniformNoise(vec2 position, float salt, float strength) {
  float u = float(hash(uvec3(uvec2(position), uint(uFrameIndex) * 4u + uint(salt))) >> 8u) / 16777216.0;
  return floor(u * strength) - floor(strength * 0.5);
}

void blendBox(inout vec3 yuv, vec3 rgb255, float alpha) {
  yuv = mix(yuv, rgbToYuv(rgb255 / 255.0), alpha);
}

void main() {
  ivec2 size = textureSize(uGraded, 0);
  ivec2 p = ivec2(int(gl_FragCoord.x), size.y - 1 - int(gl_FragCoord.y));
  vec2 pixel = vec2(p);

  vec3 rgb = texelFetch(uGraded, p, 0).rgb;
  vec3 halation = texture(uHalation, (pixel + 0.5) / vec2(size)).rgb;
  vec3 screen = 1.0 - (1.0 - rgb) * (1.0 - halation);
  rgb = rgb + (screen - rgb) * uHalationStrength;
  vec3 yuv = rgbToYuv(rgb);

  // vf_eq.c: luma through contrast, brightness and gamma; chroma through saturation. The
  // integer path used for chroma maps neutral 128 to 127.
  float v = uEq.x * (yuv.x / 255.0 - 0.5) + 0.5 + uEq.y;
  yuv.x = v <= 0.0 ? 0.0 : clamp(256.0 * pow(v, 1.0 / uEq.w) - 0.5, 0.0, 255.0);
  if (uEq.z != 1.0) yuv.yz = uEq.z * (yuv.yz - 128.0) + 127.0;

  yuv.x += uniformNoise(pixel, 0.0, uGrain.x);
  if (uGrain.y > 0.0) {
    vec2 chromaPixel = floor(pixel / 2.0);
    yuv.y += uniformNoise(chromaPixel, 1.0, uGrain.y);
    yuv.z += uniformNoise(chromaPixel, 2.0, uGrain.y);
  }
  yuv = clamp(yuv, 0.0, 255.0);

  yuv.x = clamp(yuv.x + 255.0 * uFlicker, 0.0, 255.0);

  // vf_vignette.c: cos^4 falloff from the centre, truncated to whole pixels; chroma uses the
  // factor of the top-left luma pixel of each 2x2 block.
  vec2 centre = vec2(size) / 2.0;
  vec2 offset = trunc(pixel - centre);
  vec2 chromaOffset = trunc(floor(pixel / 2.0) * 2.0 - centre);
  float lumaDistance = length(offset) / uVignetteMaxDistance;
  float chromaDistance = length(chromaOffset) / uVignetteMaxDistance;
  float lumaFactor = lumaDistance > 1.0 ? 0.0 : pow(cos(uVignetteAngle * lumaDistance), 4.0);
  float chromaFactor = chromaDistance > 1.0 ? 0.0 : pow(cos(uVignetteAngle * chromaDistance), 4.0);
  yuv.x *= lumaFactor;
  yuv.yz = (yuv.yz - 127.0) * chromaFactor + 127.0;

  for (int i = 0; i < ${MAX_WEAR_BOXES}; i++) {
    if (i >= uWearCount) break;
    vec4 rect = uWearRect[i];
    if (pixel.x >= rect.x && pixel.x < rect.z && pixel.y >= rect.y && pixel.y < rect.w) {
      blendBox(yuv, uWearColor[i].rgb, uWearColor[i].a);
    }
  }

  yuv.x = clamp(yuv.x + 255.0 * uSpliceBrightness, 0.0, 255.0);
  for (int i = 0; i < ${MAX_BANDS}; i++) {
    if (i >= uBandCount) break;
    blendBox(yuv, uBandColor[i].rgb, uBandColor[i].a);
  }

  if (uBorder) {
    vec2 gateDistance = vec2(pixel.x - clamp(pixel.x, uGate.x, uGate.y),
                             pixel.y - clamp(pixel.y, uGate.z, uGate.w));
    float matteAlpha = clamp((length(gateDistance) - uGateEdge.x) * uGateEdge.y, 0.0, 255.0) / 255.0;
    vec2 sprocketDistance = vec2(pixel.x - clamp(pixel.x, uSprocket.x, uSprocket.y),
                                 pixel.y - clamp(pixel.y, uSprocket.z, uSprocket.w));
    float sprocketMask = clamp((uSprocketEdge.x - length(sprocketDistance)) / uSprocketEdge.y, 0.0, 1.0);
    vec3 overlay = uMatte + (uSprocketColor - uMatte) * sprocketMask;
    blendBox(yuv, overlay, matteAlpha);
  }

  outColor = vec4(yuvToRgb(yuv), 1.0);
}`;

export interface LookRenderer {
  canvas: OffscreenCanvas;
  /** Draws one output frame: `frame` is the decoded source image, `frameLook` its per-time look. */
  draw(frame: TexImageSource, frameLook: FrameLook, frameIndex: number): void;
  /** Draws `frame` framed like `draw` (same size, aspect, no weave) but with no look applied. */
  drawOriginal(frame: TexImageSource): void;
  /** Releases the GPU context; the renderer cannot draw afterwards. */
  dispose(): void;
}

interface Pass {
  program: WebGLProgram;
  uniform(name: string): WebGLUniformLocation | null;
}

interface Target {
  texture: WebGLTexture;
  framebuffer: WebGLFramebuffer;
  width: number;
  height: number;
}

function compile(gl: WebGL2RenderingContext, type: number, source: string): WebGLShader {
  const shader = gl.createShader(type)!;
  gl.shaderSource(shader, source);
  gl.compileShader(shader);
  if (!gl.getShaderParameter(shader, gl.COMPILE_STATUS)) {
    throw new Error(`Shader compile failed: ${gl.getShaderInfoLog(shader)}`);
  }
  return shader;
}

function binomialKernel(size: number): number[] {
  let row = [1];
  for (let i = 1; i < size; i++) row = row.map((v, j) => v + (row[j - 1] ?? 0)).concat(1);
  const total = 2 ** (size - 1);
  return row.map((v) => v / total);
}

export function createLookRenderer(
  look: StaticLook,
  framing: Framing,
  source: SourceGeometry,
): LookRenderer {
  const { width, height } = look;
  const canvas = new OffscreenCanvas(width, height);
  const context = canvas.getContext('webgl2', { preserveDrawingBuffer: true, antialias: false });
  if (!context) throw new Error('WebGL2 is not available');
  const gl: WebGL2RenderingContext = context;

  const buffer = gl.createBuffer();
  gl.bindBuffer(gl.ARRAY_BUFFER, buffer);
  gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 1, -1, -1, 1, 1, 1]), gl.STATIC_DRAW);
  const vertexShader = compile(gl, gl.VERTEX_SHADER, VERTEX_SHADER);

  function createPass(fragmentSource: string, samplers: string[]): Pass {
    const program = gl.createProgram()!;
    gl.attachShader(program, vertexShader);
    gl.attachShader(program, compile(gl, gl.FRAGMENT_SHADER, fragmentSource));
    gl.linkProgram(program);
    if (!gl.getProgramParameter(program, gl.LINK_STATUS)) {
      throw new Error(`Program link failed: ${gl.getProgramInfoLog(program)}`);
    }
    const locations = new Map<string, WebGLUniformLocation | null>();
    const uniform = (name: string) => {
      if (!locations.has(name)) locations.set(name, gl.getUniformLocation(program, name));
      return locations.get(name)!;
    };
    gl.useProgram(program);
    const position = gl.getAttribLocation(program, 'aPosition');
    gl.enableVertexAttribArray(position);
    gl.vertexAttribPointer(position, 2, gl.FLOAT, false, 0, 0);
    samplers.forEach((name, unit) => gl.uniform1i(uniform(name), unit));
    return { program, uniform };
  }

  function createTexture(filter: number): WebGLTexture {
    const texture = gl.createTexture()!;
    gl.bindTexture(gl.TEXTURE_2D, texture);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, filter);
    gl.texParameteri(
      gl.TEXTURE_2D,
      gl.TEXTURE_MAG_FILTER,
      filter === gl.NEAREST ? filter : gl.LINEAR,
    );
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
    return texture;
  }

  function createTarget(targetWidth: number, targetHeight: number, filter: number): Target {
    const texture = createTexture(filter);
    gl.texImage2D(
      gl.TEXTURE_2D,
      0,
      gl.RGBA8,
      targetWidth,
      targetHeight,
      0,
      gl.RGBA,
      gl.UNSIGNED_BYTE,
      null,
    );
    const framebuffer = gl.createFramebuffer()!;
    gl.bindFramebuffer(gl.FRAMEBUFFER, framebuffer);
    gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, texture, 0);
    return { texture, framebuffer, width: targetWidth, height: targetHeight };
  }

  function run(pass: Pass, inputs: WebGLTexture[], target: Target | null): void {
    gl.useProgram(pass.program);
    inputs.forEach((texture, unit) => {
      gl.activeTexture(gl.TEXTURE0 + unit);
      gl.bindTexture(gl.TEXTURE_2D, texture);
    });
    gl.bindFramebuffer(gl.FRAMEBUFFER, target?.framebuffer ?? null);
    gl.viewport(0, 0, target?.width ?? width, target?.height ?? height);
    gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
  }

  const sourceTexture = createTexture(gl.LINEAR_MIPMAP_LINEAR);
  const framed = createTarget(width, height, gl.NEAREST);
  const blurredAcross = createTarget(width, height, gl.NEAREST);
  const graded = createTarget(width, height, gl.NEAREST);
  const halfWidth = Math.floor(width / 2);
  const halfHeight = Math.floor(height / 2);
  const halationBright = createTarget(halfWidth, halfHeight, gl.NEAREST);
  const halationAcross = createTarget(halfWidth, halfHeight, gl.NEAREST);
  const halationBlurred = createTarget(halfWidth, halfHeight, gl.LINEAR);

  const framePass = createPass(FRAME_FRAGMENT, ['uSource']);
  const unsharpAcross = createPass(UNSHARP_H_FRAGMENT, ['uFrame']);
  const gradePass = createPass(GRADE_FRAGMENT, ['uFrame', 'uBlurred']);
  const thresholdPass = createPass(HALATION_THRESHOLD_FRAGMENT, ['uGraded']);
  const gaussianPass = createPass(GAUSSIAN_FRAGMENT, ['uSource']);
  const finishPass = createPass(FINISH_FRAGMENT, ['uGraded', 'uHalation']);

  // Static uniforms.
  const kernel = binomialKernel(look.unsharp.size);
  const kernelUniform = new Float32Array(MAX_KERNEL);
  kernelUniform.set(kernel);
  const half = (look.unsharp.size - 1) / 2;
  gl.useProgram(unsharpAcross.program);
  gl.uniform1fv(unsharpAcross.uniform('uKernel[0]'), kernelUniform);
  gl.uniform1i(unsharpAcross.uniform('uHalf'), half);

  gl.useProgram(gradePass.program);
  gl.uniform1fv(gradePass.uniform('uKernel[0]'), kernelUniform);
  gl.uniform1i(gradePass.uniform('uHalf'), half);
  gl.uniform1f(gradePass.uniform('uLumaAmount'), look.unsharp.lumaAmount);
  gl.uniform1f(gradePass.uniform('uChromaAmount'), look.unsharp.chromaAmount);
  // Row-major mixer data with transpose=true yields the matrix as written.
  gl.uniformMatrix3fv(gradePass.uniform('uMixer'), true, look.grade.mixer);
  gl.uniform3fv(gradePass.uniform('uShadows'), look.grade.shadows);
  gl.uniform3fv(gradePass.uniform('uMidtones'), look.grade.midtones);
  gl.uniform3fv(gradePass.uniform('uHighlights'), look.grade.highlights);

  const { halation } = look;
  const halfSigma = halation ? halation.sigma / 2 : 1;
  if (halation) {
    gl.useProgram(thresholdPass.program);
    gl.uniform3fv(thresholdPass.uniform('uThreshold'), halation.thresholds);
    gl.uniform3fv(thresholdPass.uniform('uGain'), halation.gains);
    gl.useProgram(gaussianPass.program);
    gl.uniform1f(gaussianPass.uniform('uSigma'), halfSigma);
    gl.uniform1i(gaussianPass.uniform('uRadius'), Math.ceil(3 * halfSigma));
  }

  gl.useProgram(framePass.program);
  gl.uniform2f(framePass.uniform('uImageSize'), framing.imageWidth, framing.imageHeight);
  const [ax, bx, cx, ay, by, cy] = displayToTexture(source.rotation, source.flip);
  gl.uniform3f(framePass.uniform('uTextureRowX'), ax, bx, cx);
  gl.uniform3f(framePass.uniform('uTextureRowY'), ay, by, cy);

  gl.useProgram(finishPass.program);
  const finish = finishPass.uniform;
  gl.uniform1f(finish('uHalationStrength'), halation?.strength ?? 0);
  gl.uniform4f(
    finish('uEq'),
    look.eq.contrast,
    look.eq.brightness,
    look.eq.saturation,
    look.eq.gamma,
  );
  gl.uniform2f(finish('uGrain'), look.grain.luma, look.grain.chroma);
  gl.uniform1f(finish('uVignetteAngle'), look.vignetteAngle);
  gl.uniform1f(finish('uVignetteMaxDistance'), Math.hypot(width / 2, height / 2));
  gl.uniform1i(finish('uBorder'), look.border ? 1 : 0);
  if (look.border) {
    const { gate, sprocket } = look.border;
    gl.uniform4f(
      finish('uGate'),
      gate.x0 + gate.radius,
      gate.x1 - gate.radius,
      gate.y0 + gate.radius,
      gate.y1 - gate.radius,
    );
    gl.uniform2f(finish('uGateEdge'), gate.radius - gate.feather / 2, 255 / gate.feather);
    gl.uniform4f(
      finish('uSprocket'),
      sprocket.x0 + sprocket.radius,
      sprocket.x1 - sprocket.radius,
      sprocket.y0 + sprocket.radius,
      sprocket.y1 - sprocket.radius,
    );
    gl.uniform2f(finish('uSprocketEdge'), sprocket.radius + sprocket.feather / 2, sprocket.feather);
    gl.uniform3fv(finish('uMatte'), look.border.matte);
    gl.uniform3fv(finish('uSprocketColor'), look.border.sprocketColor);
  }

  const wearRects = new Float32Array(MAX_WEAR_BOXES * 4);
  const wearColors = new Float32Array(MAX_WEAR_BOXES * 4);
  const bandColors = new Float32Array(MAX_BANDS * 4);

  function frameInto(image: TexImageSource, cropX: number, cropY: number): void {
    gl.bindTexture(gl.TEXTURE_2D, sourceTexture);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, image);
    gl.generateMipmap(gl.TEXTURE_2D);
    gl.useProgram(framePass.program);
    gl.uniform2f(
      framePass.uniform('uWindowOffset'),
      cropX - framing.originX,
      cropY - framing.originY,
    );
    run(framePass, [sourceTexture], framed);
  }

  return {
    canvas,
    dispose() {
      gl.getExtension('WEBGL_lose_context')?.loseContext();
    },
    drawOriginal(frame) {
      frameInto(frame, look.weave.margin, look.weave.margin);
      // The canvas counts rows from the bottom, so the blit flips the top-down target once.
      gl.bindFramebuffer(gl.READ_FRAMEBUFFER, framed.framebuffer);
      gl.bindFramebuffer(gl.DRAW_FRAMEBUFFER, null);
      gl.blitFramebuffer(0, 0, width, height, 0, height, width, 0, gl.COLOR_BUFFER_BIT, gl.NEAREST);
    },
    draw(frame, frameLook, frameIndex) {
      frameInto(frame, frameLook.cropX, frameLook.cropY);
      run(unsharpAcross, [framed.texture], blurredAcross);
      run(gradePass, [framed.texture, blurredAcross.texture], graded);

      if (halation) {
        run(thresholdPass, [graded.texture], halationBright);
        gl.useProgram(gaussianPass.program);
        gl.uniform2i(gaussianPass.uniform('uDirection'), 1, 0);
        run(gaussianPass, [halationBright.texture], halationAcross);
        gl.uniform2i(gaussianPass.uniform('uDirection'), 0, 1);
        run(gaussianPass, [halationAcross.texture], halationBlurred);
      }

      const wear = frameLook.wear.slice(0, MAX_WEAR_BOXES);
      wear.forEach((box, i) => {
        wearRects.set([box.x0, box.y0, box.x1, box.y1], i * 4);
        wearColors.set([...box.rgb, box.alpha], i * 4);
      });
      const bands = frameLook.splice.bands.slice(0, MAX_BANDS);
      bands.forEach((box, i) => bandColors.set([...box.rgb, box.alpha], i * 4));

      gl.useProgram(finishPass.program);
      gl.uniform1f(finish('uFrameIndex'), frameIndex);
      gl.uniform1f(finish('uFlicker'), frameLook.flicker);
      gl.uniform1i(finish('uWearCount'), wear.length);
      gl.uniform4fv(finish('uWearRect[0]'), wearRects);
      gl.uniform4fv(finish('uWearColor[0]'), wearColors);
      gl.uniform1f(finish('uSpliceBrightness'), frameLook.splice.brightness);
      gl.uniform1i(finish('uBandCount'), bands.length);
      gl.uniform4fv(finish('uBandColor[0]'), bandColors);
      run(finishPass, [graded.texture, halationBlurred.texture], null);
    },
  };
}
