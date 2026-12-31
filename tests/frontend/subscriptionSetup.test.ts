import { test } from 'node:test';
import assert from 'node:assert/strict';
import { subscriptionEffortChoice, subscriptionModelChoice, subscriptionStatusText, subscriptionUsageText, SubscriptionStatus } from '../../src/subscriptionSetup';

const base: SubscriptionStatus = {
  state: 'signed_out', configured: false, models: [], file_access: 'project', usage: { state: 'unavailable' }
};

test('ChatGPT setup states use clear status without claiming a working connection', () => {
  assert.match(subscriptionStatusText(base), /Connect your ChatGPT account/);
  assert.match(subscriptionStatusText({ ...base, state: 'missing_runtime' }), /not installed/);
  assert.match(subscriptionStatusText({ ...base, state: 'incompatible_runtime' }), /not compatible/);
  assert.match(subscriptionStatusText({ ...base, state: 'installing' }), /in progress/);
  assert.match(subscriptionStatusText({ ...base, state: 'connecting' }), /Waiting/);
  assert.match(subscriptionStatusText({ ...base, state: 'expired' }), /expired/);
  assert.match(subscriptionStatusText({ ...base, state: 'limited' }), /limit reached/);
  assert.match(subscriptionStatusText({ ...base, state: 'offline' }), /offline/);
  assert.match(subscriptionStatusText({ ...base, state: 'error' }), /could not start/);
});

test('usage copy is account scoped and never promises API fallback', () => {
  assert.match(subscriptionUsageText({ state: 'available' }), /shared across your account/);
  assert.match(subscriptionUsageText({ state: 'unavailable' }), /unavailable/);
  assert.match(subscriptionUsageText({ state: 'limited', reset_at: 'tomorrow' }), /Resets tomorrow/);
  assert.match(subscriptionUsageText({ state: 'limited' }), /No automatic API fallback/);
  assert.match(subscriptionUsageText({ state: 'available', remaining_percent: 40 }), /40% remaining/);
  assert.doesNotMatch(subscriptionUsageText({ state: 'available', remaining_percent: -1 }), /remaining/);
});

test('setup follows the account recommendation while retaining explicit unavailable choices', () => {
  const status: SubscriptionStatus = { ...base, state: 'connected', configured: true,
    models: [{ id: 'first', efforts: [] }, { id: 'recommended', efforts: [], is_default: true }] };
  assert.equal(subscriptionModelChoice(status, '', '', false), 'recommended');
  assert.equal(subscriptionModelChoice(status, '', 'first', false), 'first');
  assert.equal(subscriptionModelChoice(status, '', 'first', true), 'recommended');
  assert.equal(subscriptionModelChoice(status, 'saved-old', 'first', true), 'saved-old');
});

test('new account recommendation clears an unsaved effort while preserving a saved one', () => {
  const priorModel = 'old-model';
  const next: SubscriptionStatus = { ...base, state: 'connected', configured: true,
    models: [{ id: 'low-only', efforts: ['low'], is_default: true }] };
  const chosen = subscriptionModelChoice(next, '', priorModel, true);
  assert.equal(chosen, 'low-only');
  assert.equal(subscriptionEffortChoice('', 'high', chosen !== priorModel, true), '');
  assert.equal(subscriptionEffortChoice('high', 'low', chosen !== priorModel, true), 'high');
  assert.equal(subscriptionEffortChoice('', 'high', false, true), 'high');
});

test('normal refresh keeps an explicitly selected Model default effort', () => {
  // Empty is a deliberate choice after the picker has been initialized.
  assert.equal(subscriptionEffortChoice('high', '', false, true), '');
  assert.equal(subscriptionEffortChoice('high', '', false, false), 'high');
});

test('catalog refresh preserves the picker selection ahead of saved notebook defaults', () => {
  const status: SubscriptionStatus = { ...base, state: 'connected', configured: true,
    models: [{ id: 'saved-default', efforts: [] }] };
  // A deliberately selected model stays visible even when the catalog removes it.
  assert.equal(subscriptionModelChoice(status, 'saved-default', 'selected-model', false), 'selected-model');
  // A different account still starts from the explicit notebook choice.
  assert.equal(subscriptionModelChoice(status, 'saved-default', 'selected-model', true), 'saved-default');
});
