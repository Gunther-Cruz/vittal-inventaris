for (const pair of document.querySelectorAll('[data-planned-pair]')) {
  const choice = pair.querySelector('input[type="checkbox"]');
  if (!choice) continue;
  const details = pair.querySelector('[data-pair-details]');
  const update = () => {
    details.hidden = !choice.checked;
    for (const field of details.querySelectorAll('input, select')) field.disabled = !choice.checked;
  };
  choice.addEventListener('change', update);
  update();
}

for (const action of document.querySelectorAll('[data-execution]')) {
  const executed = action.querySelector('[data-executed]');
  const quantityLabel = action.querySelector('[data-execution-quantity]');
  const quantity = quantityLabel?.querySelector('input');
  const legacyQuantity = action.querySelector('[data-legacy-quantity]');
  const recordedZero = action.querySelector('[data-recorded-zero]');
  const reasonLabel = action.querySelector('[data-execution-reason]');
  const reason = reasonLabel.querySelector('input');

  const update = () => {
    if (quantity) {
      quantityLabel.hidden = executed.value !== 'true';
      quantity.disabled = quantityLabel.hidden;
      quantity.min = executed.value === 'true' ? '1' : '0';
    }
    if (recordedZero) recordedZero.disabled = executed.value !== 'false';
    if (legacyQuantity) {
      legacyQuantity.disabled = (executed.value === 'false' && legacyQuantity.value !== '0') ||
        (executed.value === 'true' && legacyQuantity.value === '0');
    }
    const actual = [quantity, recordedZero, legacyQuantity].find((field) => field && !field.disabled)?.value ?? '';
    const planned = action.dataset.plannedQuantity;
    const changed = executed.value !== '' &&
      (executed.value !== action.dataset.planned || (planned !== '' && actual !== '' && Number(actual) !== Number(planned)));
    reasonLabel.hidden = !changed;
    reason.required = changed;
    reason.setCustomValidity(changed && !reason.value.trim() ? 'Explique a diferença em relação ao planejamento.' : '');
  };

  action.addEventListener('input', update);
  action.addEventListener('change', update);
  update();
}
