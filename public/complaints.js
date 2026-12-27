((global) => {
  'use strict';

  const TICKET_ID = 'IDGAF-404';
  const RESPONSE_ETA = 'The heat death of the universe';
  const SHRED_DURATION_MS = 740;
  const GRIEVANCE_CATEGORIES = Object.freeze([
    'Unannounced departure announcement',
    'Middle seat next to the lavatory',
    'Gate agent tone and professionalism',
    'Emotional baggage weight allowance',
    'General outrage (other)'
  ]);

  let instanceCounter = 0;
  const activeInstances = new WeakMap();

  function createEl(tag, className, text) {
    const el = document.createElement(tag);
    if (className) {
      el.className = className;
    }
    if (text !== undefined) {
      el.textContent = text;
    }
    return el;
  }

  function prefersReducedMotion() {
    if (typeof global.matchMedia !== 'function') {
      return true;
    }
    return global.matchMedia('(prefers-reduced-motion: reduce)').matches;
  }

  function mount(containerEl, options) {
    if (!containerEl || containerEl.nodeType !== 1) {
      throw new TypeError('IDGAFComplaints.mount requires a valid DOM element.');
    }

    const existing = activeInstances.get(containerEl);
    if (existing) {
      existing.destroy();
    }

    const opts = options && typeof options === 'object' ? options : {};
    const onShred = typeof opts.onShred === 'function' ? opts.onShred : null;

    instanceCounter += 1;
    const prefix = 'complaints-desk-' + instanceCounter;
    const headingId = prefix + '-heading';
    const categoryId = prefix + '-category';
    const inputId = prefix + '-input';
    const hintId = prefix + '-hint';

    let shredCount = 0;
    let shredTimer = null;
    let shredding = false;
    let destroyed = false;

    const root = createEl('div', 'complaints-root');
    const panel = createEl('div', 'complaints-panel');
    panel.setAttribute('role', 'region');
    panel.setAttribute('aria-labelledby', headingId);

    const header = createEl('div', 'complaints-header');
    const eyebrow = createEl('p', 'complaints-eyebrow');
    const slash = createEl('span', 'complaints-slash', '///');
    slash.setAttribute('aria-hidden', 'true');
    eyebrow.append(slash, document.createTextNode('CHIEFGYK3D INTERNATIONAL / PASSENGER RELATIONS'));

    const heading = createEl('h2', 'complaints-heading', 'Customer Complaint Desk');
    heading.id = headingId;

    const subtitle = createEl(
      'p',
      'complaints-subtitle',
      'Your feedback is very important to us. Please route it directly into the paper shredder.'
    );
    header.append(eyebrow, heading, subtitle);

    const privacy = createEl('p', 'complaints-privacy');
    const privacyBadge = createEl('span', 'complaints-privacy-badge', 'LOCAL ONLY:');
    privacy.append(
      privacyBadge,
      document.createTextNode(
        'Everything you type stays in your browser and is discarded immediately. ' +
          'No server, no database, no logs, and no delivery mechanism.'
      )
    );

    const layout = createEl('div', 'complaints-layout');
    const intake = createEl('div', 'complaints-intake');

    const categoryField = createEl('div', 'complaints-field');
    const categoryLabel = createEl('label', 'complaints-label', 'Nature of grievance');
    categoryLabel.setAttribute('for', categoryId);
    const categorySelect = createEl('select', 'complaints-select');
    categorySelect.id = categoryId;
    categorySelect.setAttribute('autocomplete', 'off');
    GRIEVANCE_CATEGORIES.forEach((label) => {
      const opt = createEl('option', '', label);
      opt.value = label;
      categorySelect.append(opt);
    });
    categoryField.append(categoryLabel, categorySelect);

    const textField = createEl('div', 'complaints-field');
    const textLabel = createEl('label', 'complaints-label', 'Statement of complaint');
    textLabel.setAttribute('for', inputId);
    const textarea = createEl('textarea', 'complaints-textarea');
    textarea.id = inputId;
    textarea.rows = 5;
    textarea.maxLength = 4000;
    textarea.setAttribute('autocomplete', 'off');
    textarea.setAttribute('autocorrect', 'off');
    textarea.setAttribute('aria-describedby', hintId);
    textarea.placeholder = 'Explain in eight paragraphs why you are leaving...';

    const hint = createEl(
      'p',
      'complaints-hint',
      'Stays in this browser tab only. Discarded immediately when shredded or cleared.'
    );
    hint.id = hintId;
    textField.append(textLabel, textarea, hint);

    const actions = createEl('div', 'complaints-actions');
    const shredBtn = createEl('button', 'complaints-btn complaints-btn--primary', 'Submit to Shredder');
    shredBtn.type = 'button';
    shredBtn.setAttribute('data-action', 'shred');

    const clearBtn = createEl('button', 'complaints-btn complaints-btn--secondary', 'Clear Desk');
    clearBtn.type = 'button';
    clearBtn.setAttribute('data-action', 'clear');
    actions.append(shredBtn, clearBtn);

    const status = createEl('p', 'complaints-status');
    status.setAttribute('role', 'status');
    status.setAttribute('aria-live', 'polite');
    status.setAttribute('aria-atomic', 'true');

    intake.append(categoryField, textField, actions, status);

    const machineColumn = createEl('div', 'complaints-machine-column');

    const shredder = createEl('div', 'complaints-shredder');
    shredder.setAttribute('data-state', 'ready');
    shredder.setAttribute('aria-hidden', 'true');

    const shredderTop = createEl('div', 'complaints-shredder-top');
    const shredderModel = createEl('span', '', 'SHRED-MASTER 404');
    const led = createEl('span', 'complaints-led');
    const ledDot = createEl('span', 'complaints-led-dot');
    const ledLabel = createEl('span', '', 'READY');
    led.append(ledDot, ledLabel);
    shredderTop.append(shredderModel, led);

    const feedStage = createEl('div', 'complaints-feed-stage');
    const paper = createEl('div', 'complaints-paper');
    const paperTitle = createEl('span', 'complaints-paper-title', 'IDGAF FORM 404');
    paper.append(
      paperTitle,
      createEl('span', 'complaints-paper-line'),
      createEl('span', 'complaints-paper-line complaints-paper-line--short'),
      createEl('span', 'complaints-paper-line')
    );
    feedStage.append(paper);

    const slot = createEl('div', 'complaints-slot');
    slot.append(createEl('div', 'complaints-slot-mouth'));

    const bin = createEl('div', 'complaints-bin');
    const strips = createEl('div', 'complaints-strips');
    for (let i = 0; i < 7; i += 1) {
      strips.append(createEl('span', 'complaints-strip'));
    }
    const binLabel = createEl('span', 'complaints-bin-label', 'DIRECT TO /DEV/NULL');
    bin.append(strips, binLabel);

    shredder.append(shredderTop, feedStage, slot, bin);

    const receipt = createEl('div', 'complaints-receipt');
    receipt.hidden = true;
    receipt.setAttribute('data-receipt', 'true');

    const receiptTitle = createEl('h3', 'complaints-receipt-title', 'Complaint Filed and Destroyed');
    const receiptList = createEl('dl', 'complaints-receipt-list');

    function addReceiptRow(termText, valueText, valueClass) {
      const row = createEl('div', 'complaints-receipt-row');
      const dt = createEl('dt', 'complaints-receipt-term', termText);
      const dd = createEl('dd', valueClass ? 'complaints-receipt-value ' + valueClass : 'complaints-receipt-value', valueText);
      row.append(dt, dd);
      receiptList.append(row);
      return dd;
    }

    const ticketValue = addReceiptRow('Reference Ticket', TICKET_ID, 'complaints-receipt-ticket');
    ticketValue.setAttribute('data-field', 'ticket');
    const etaValue = addReceiptRow('Estimated Response (ETA)', RESPONSE_ETA);
    etaValue.setAttribute('data-field', 'eta');
    addReceiptRow('Transmission Status', '0 bytes sent (discarded locally)');
    const countValue = addReceiptRow('Shredded This Visit', '0');
    countValue.setAttribute('data-field', 'count');

    const receiptActions = createEl('div', 'complaints-receipt-actions');
    const anotherBtn = createEl('button', 'complaints-btn complaints-btn--secondary', 'File Another Complaint');
    anotherBtn.type = 'button';
    anotherBtn.setAttribute('data-action', 'another');
    receiptActions.append(anotherBtn);

    receipt.append(receiptTitle, receiptList, receiptActions);
    machineColumn.append(shredder, receipt);

    layout.append(intake, machineColumn);
    panel.append(header, privacy, layout);
    root.append(panel);

    containerEl.replaceChildren(root);

    function setStatus(message, tone) {
      status.className = tone ? 'complaints-status complaints-status--' + tone : 'complaints-status';
      status.textContent = message;
    }

    function clearPendingTimer() {
      if (shredTimer !== null) {
        global.clearTimeout(shredTimer);
        shredTimer = null;
      }
      shredding = false;
      shredBtn.disabled = false;
    }

    function discardInputImmediately() {
      textarea.value = '';
      textarea.removeAttribute('aria-invalid');
      categorySelect.selectedIndex = 0;
    }

    function finalizeShred() {
      if (destroyed) {
        return;
      }
      shredTimer = null;
      shredding = false;
      shredBtn.disabled = false;
      shredCount += 1;
      shredder.setAttribute('data-state', 'shredded');
      ledLabel.textContent = 'SHREDDED';
      countValue.textContent = String(shredCount);
      receipt.hidden = false;
      setStatus(
        'Complaint shredded locally and discarded. Ticket ' +
          TICKET_ID +
          '. Estimated response: ' +
          RESPONSE_ETA +
          '.',
        'success'
      );

      if (onShred) {
        try {
          onShred({
            shredded: true,
            count: shredCount,
            ticketId: TICKET_ID
          });
        } catch (_err) {
          // Callback errors must never disrupt local cleanup or leak text.
        }
      }
    }

    function handleShred() {
      if (destroyed || shredding) {
        return;
      }

      const hasComplaintText = textarea.value.trim().length > 0;
      if (!hasComplaintText) {
        textarea.value = '';
        textarea.setAttribute('aria-invalid', 'true');
        setStatus(
          'Nothing to shred. Enter a complaint first. Even imaginary paperwork requires ink.',
          'error'
        );
        textarea.focus();
        return;
      }

      // Discard user input immediately before animating or updating status.
      discardInputImmediately();

      if (prefersReducedMotion()) {
        finalizeShred();
        return;
      }

      shredding = true;
      shredBtn.disabled = true;
      shredder.setAttribute('data-state', 'ready');
      // Force layout flush so consecutive shreds always replay CSS keyframes.
      void shredder.offsetWidth;
      shredder.setAttribute('data-state', 'shredding');
      ledLabel.textContent = 'SHREDDING';
      setStatus('Routing complaint directly to shredder...', 'info');
      shredTimer = global.setTimeout(finalizeShred, SHRED_DURATION_MS);
    }

    function handleClear() {
      if (destroyed) {
        return;
      }
      clearPendingTimer();
      discardInputImmediately();
      shredder.setAttribute('data-state', 'ready');
      ledLabel.textContent = 'READY';
      setStatus('Complaint text cleared and discarded locally.', 'info');
      textarea.focus();
    }

    function handleAnother() {
      if (destroyed) {
        return;
      }
      clearPendingTimer();
      discardInputImmediately();
      shredder.setAttribute('data-state', 'ready');
      ledLabel.textContent = 'READY';
      setStatus('Shredder ready for your next grievance.', 'info');
      textarea.focus();
    }

    function handleInput() {
      if (textarea.getAttribute('aria-invalid') === 'true') {
        textarea.removeAttribute('aria-invalid');
        setStatus('', '');
      }
    }

    function handleKeydown(event) {
      if ((event.ctrlKey || event.metaKey) && event.key === 'Enter') {
        event.preventDefault();
        handleShred();
      }
    }

    function blockAccidentalSubmit(event) {
      event.preventDefault();
      event.stopPropagation();
    }

    shredBtn.addEventListener('click', handleShred);
    clearBtn.addEventListener('click', handleClear);
    anotherBtn.addEventListener('click', handleAnother);
    textarea.addEventListener('input', handleInput);
    textarea.addEventListener('keydown', handleKeydown);

    const ancestorForm = typeof containerEl.closest === 'function' ? containerEl.closest('form') : null;
    root.addEventListener('submit', blockAccidentalSubmit, true);
    if (ancestorForm) {
      ancestorForm.addEventListener('submit', blockAccidentalSubmit, true);
    }

    function reset() {
      if (destroyed) {
        return;
      }
      clearPendingTimer();
      discardInputImmediately();
      shredCount = 0;
      countValue.textContent = '0';
      receipt.hidden = true;
      shredder.setAttribute('data-state', 'ready');
      ledLabel.textContent = 'READY';
      setStatus('', '');
    }

    function destroy() {
      if (destroyed) {
        return;
      }
      destroyed = true;
      clearPendingTimer();
      discardInputImmediately();
      shredBtn.removeEventListener('click', handleShred);
      clearBtn.removeEventListener('click', handleClear);
      anotherBtn.removeEventListener('click', handleAnother);
      textarea.removeEventListener('input', handleInput);
      textarea.removeEventListener('keydown', handleKeydown);
      root.removeEventListener('submit', blockAccidentalSubmit, true);
      if (ancestorForm) {
        ancestorForm.removeEventListener('submit', blockAccidentalSubmit, true);
      }
      containerEl.replaceChildren();
      activeInstances.delete(containerEl);
    }

    const controller = Object.freeze({
      destroy,
      reset,
      getShredCount: () => shredCount
    });

    activeInstances.set(containerEl, controller);

    if (opts.autoFocus) {
      textarea.focus();
    }

    return controller;
  }

  global.IDGAFComplaints = Object.freeze({
    mount,
    TICKET_ID,
    RESPONSE_ETA
  });
})(typeof window !== 'undefined' ? window : globalThis);
