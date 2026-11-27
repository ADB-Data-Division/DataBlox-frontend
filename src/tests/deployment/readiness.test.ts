import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { spawnSync } from 'node:child_process';
import { GET } from '@/app/api/metadata/route';

const dockerfile = readFileSync(resolve(__dirname, '../../../Dockerfile'), 'utf8');
const healthcheck = JSON.parse(dockerfile.match(/^HEALTHCHECK .* CMD (.+)$/m)![1]);

test('readiness endpoint responds without an Auth0 session', async () => {
  const response = await GET();
  expect(response.status).toBe(200);
  expect(await response.json()).toMatchObject({ status: 'ok' });
});

test.each([
  [200, '{"status":"ok"}', 0],
  [404, '{"status":"ok"}', 1],
  [500, '{"status":"ok"}', 1],
  [200, '{"status":"starting"}', 1],
  [200, 'invalid JSON', 1],
])('container probe handles HTTP %i with %s', (status, body, expected) => {
  const result = spawnSync(process.execPath, [
    '-e',
    `globalThis.fetch = async () => new Response(${JSON.stringify(body)}, {status: ${status}}); ${healthcheck[2]}`,
  ], { timeout: 5000 });
  expect(result.error).toBeUndefined();
  expect(result.status).toBe(expected);
});

test('container probe fails when the request fails or times out', () => {
  const result = spawnSync(process.execPath, [
    '-e',
    `globalThis.fetch = async () => { throw new Error('request failed'); }; ${healthcheck[2]}`,
  ], { timeout: 5000 });
  expect(result.error).toBeUndefined();
  expect(result.status).toBe(1);
});
