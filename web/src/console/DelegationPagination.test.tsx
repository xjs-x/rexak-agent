// @vitest-environment jsdom
import { afterEach, expect, test, vi } from 'vitest';
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { api, type DelegationList } from '../api/client';
import { DelegationPanel } from './Ultra';

afterEach(() => { cleanup(); vi.restoreAllMocks(); });

const stamp = new Date().toISOString();
function task(index: number): DelegationList['tasks'][number] {
  return {
    id: `delegation-${index}`, worker_id: `worker-secret-${index}`, objective: `任务 ${index}`,
    state: 'completed', summary: '', parent_session_id: 'session-1', parent_run_id: 'run-1',
    parent_tool_call_id: 'call-1', a2a_task_id: `a2a-secret-${index}`, remote_state: null,
    result_artifact_id: `artifact-secret-${index}`, diagnostic: null, cancel_requested: false,
    created_at: stamp, updated_at: stamp,
  };
}

test('collaboration list loads beyond the first 100 rows without exposing internal ids', async () => {
  const first = Array.from({ length: 100 }, (_, index) => task(index + 1));
  const second = Array.from({ length: 5 }, (_, index) => task(index + 101));
  vi.spyOn(api, 'delegations').mockImplementation(async (_sessionId, before) => before
    ? { tasks: second, runtime: 'pi', note: '', total: 105, loaded: 105, has_more: false, next_before: null }
    : { tasks: first, runtime: 'pi', note: '', total: 105, loaded: 100, has_more: true, next_before: 'older-page' });
  const view = render(<DelegationPanel sessionId="session-1" />);

  expect(await screen.findByText('任务 1')).toBeTruthy();
  expect(view.container.textContent).toContain('100 / 105');
  expect(view.container.textContent).not.toContain('worker-secret');
  expect(view.container.textContent).not.toContain('artifact-secret');
  expect(view.container.textContent).not.toContain('a2a-secret');

  fireEvent.click(screen.getByText('子任务'));
  fireEvent.click(screen.getByRole('button', { name: '加载更多任务' }));
  expect(await screen.findByText('任务 105')).toBeTruthy();
  await waitFor(() => expect(screen.queryByRole('button', { name: '加载更多任务' })).toBeNull());
  expect(view.container.querySelector('.dg-count')?.textContent).toBe('105');
});
