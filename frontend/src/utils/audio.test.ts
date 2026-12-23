import test from 'node:test';
import assert from 'node:assert/strict';
import { computeRms, encodeWavPcm16, floatTo16BitPCM } from './audio';

test('encodeWavPcm16 produces valid 44-byte RIFF/WAVE header', () => {
  const samples = new Float32Array([0, 0.5, -0.5, 1, -1]);
  const wav = encodeWavPcm16(samples, 16000);
  assert.equal(wav.byteLength, 44 + samples.length * 2);

  const view = new DataView(wav);
  const riff = String.fromCharCode(
    view.getUint8(0),
    view.getUint8(1),
    view.getUint8(2),
    view.getUint8(3)
  );
  const wave = String.fromCharCode(
    view.getUint8(8),
    view.getUint8(9),
    view.getUint8(10),
    view.getUint8(11)
  );
  assert.equal(riff, 'RIFF');
  assert.equal(wave, 'WAVE');
  assert.equal(view.getUint32(24, true), 16000);
  assert.equal(view.getUint16(34, true), 16);
});

test('computeRms computes accurate root-mean-square amplitude', () => {
  const silent = new Float32Array([0, 0, 0, 0]);
  assert.equal(computeRms(silent), 0);
  const constant = new Float32Array([0.5, -0.5, 0.5, -0.5]);
  assert.ok(Math.abs(computeRms(constant) - 0.5) < 1e-6);
});

test('floatTo16BitPCM clamps values safely', () => {
  const pcm = floatTo16BitPCM(new Float32Array([2.5, -2.5, 0]));
  assert.equal(pcm[0], 32767);
  assert.equal(pcm[1], -32768);
  assert.equal(pcm[2], 0);
});
