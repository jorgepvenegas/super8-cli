import type { GradeUniforms } from './grade';

const VERTEX_SHADER = `#version 300 es
in vec2 aPosition;
uniform vec2 uCropScale;
out vec2 vUv;
void main() {
  // Image row 0 is the top row, so clip-space +y maps to v = 0.
  vec2 uv = vec2(aPosition.x * 0.5 + 0.5, 0.5 - aPosition.y * 0.5);
  vUv = 0.5 + (uv - 0.5) * uCropScale;
  gl_Position = vec4(aPosition, 0.0, 1.0);
}`;

// Single source string; later phases add stages (halation, grain, vignette...) here.
export const FRAGMENT_SHADER = `#version 300 es
precision highp float;
in vec2 vUv;
uniform sampler2D uFrame;
uniform mat3 uMixer;
uniform vec3 uShadows;
uniform vec3 uMidtones;
uniform vec3 uHighlights;
uniform float uContrast;
uniform float uBrightness;
uniform float uSaturation;
uniform float uGamma;
out vec4 outColor;

void main() {
  vec3 rgb = clamp(uMixer * texture(uFrame, vUv).rgb, 0.0, 1.0);

  // FFmpeg vf_colorbalance.c, non-preserve-lightness mode.
  float lightness = (max(rgb.r, max(rgb.g, rgb.b)) + min(rgb.r, min(rgb.g, rgb.b))) * 0.5;
  const float a = 4.0;
  const float b = 0.333;
  const float scale = 0.7;
  float shadowW = clamp((b - lightness) * a + 0.5, 0.0, 1.0) * scale;
  float midW = clamp((lightness - b) * a + 0.5, 0.0, 1.0)
             * clamp((1.0 - lightness - b) * a + 0.5, 0.0, 1.0) * scale;
  float highW = clamp((lightness + b - 1.0) * a + 0.5, 0.0, 1.0) * scale;
  rgb = clamp(rgb + uShadows * shadowW + uMidtones * midW + uHighlights * highW, 0.0, 1.0);

  // eq: contrast/brightness/gamma shape luma; saturation scales chroma.
  float luma = dot(rgb, vec3(0.2126, 0.7152, 0.0722));
  float curved = pow(clamp((luma - 0.5) * uContrast + 0.5 + uBrightness, 0.0, 1.0), 1.0 / uGamma);
  outColor = vec4(clamp(vec3(curved) + (rgb - luma) * uSaturation, 0.0, 1.0), 1.0);
}`;

export interface GradeRenderer {
  canvas: OffscreenCanvas;
  /** Draws `frame` scaled to cover the canvas and centre-cropped (CLI `crop` aspect mode). */
  draw(frame: TexImageSource, sourceWidth: number, sourceHeight: number): void;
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

export function createGradeRenderer(
  width: number,
  height: number,
  grade: GradeUniforms,
): GradeRenderer {
  const canvas = new OffscreenCanvas(width, height);
  const gl = canvas.getContext('webgl2', { preserveDrawingBuffer: true });
  if (!gl) throw new Error('WebGL2 is not available');

  const program = gl.createProgram()!;
  gl.attachShader(program, compile(gl, gl.VERTEX_SHADER, VERTEX_SHADER));
  gl.attachShader(program, compile(gl, gl.FRAGMENT_SHADER, FRAGMENT_SHADER));
  gl.linkProgram(program);
  if (!gl.getProgramParameter(program, gl.LINK_STATUS)) {
    throw new Error(`Program link failed: ${gl.getProgramInfoLog(program)}`);
  }
  gl.useProgram(program);

  const buffer = gl.createBuffer();
  gl.bindBuffer(gl.ARRAY_BUFFER, buffer);
  gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 1, -1, -1, 1, 1, 1]), gl.STATIC_DRAW);
  const position = gl.getAttribLocation(program, 'aPosition');
  gl.enableVertexAttribArray(position);
  gl.vertexAttribPointer(position, 2, gl.FLOAT, false, 0, 0);

  const texture = gl.createTexture();
  gl.bindTexture(gl.TEXTURE_2D, texture);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);

  const uniform = (name: string) => gl.getUniformLocation(program, name);
  // Row-major mixer data with transpose=true yields the matrix as written.
  gl.uniformMatrix3fv(uniform('uMixer'), true, grade.mixer);
  gl.uniform3fv(uniform('uShadows'), grade.shadows);
  gl.uniform3fv(uniform('uMidtones'), grade.midtones);
  gl.uniform3fv(uniform('uHighlights'), grade.highlights);
  gl.uniform1f(uniform('uContrast'), grade.contrast);
  gl.uniform1f(uniform('uBrightness'), grade.brightness);
  gl.uniform1f(uniform('uSaturation'), grade.saturation);
  gl.uniform1f(uniform('uGamma'), grade.gamma);
  const cropScale = uniform('uCropScale');
  gl.viewport(0, 0, width, height);

  return {
    canvas,
    draw(frame, sourceWidth, sourceHeight) {
      const cover = Math.max(width / sourceWidth, height / sourceHeight);
      gl.uniform2f(cropScale, width / cover / sourceWidth, height / cover / sourceHeight);
      gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, frame);
      gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
    },
  };
}
