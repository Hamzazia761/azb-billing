const form = document.getElementById('billingForm');
const clearStorageButton = document.getElementById('clearStorage');

const fields = {
  name: document.getElementById('name'),
  street: document.getElementById('street'),
  meterNo: document.getElementById('meterNo'),
  phase: document.getElementById('phase'),
  connectionDate: document.getElementById('connectionDate'),
  readingDate: document.getElementById('readingDate'),
  issueDate: document.getElementById('issueDate'),
  dueDate: document.getElementById('dueDate'),
  previousReading: document.getElementById('previousReading'),
  presentReading: document.getElementById('presentReading'),
  unitRate: document.getElementById('unitRate'),
  currentBill: document.getElementById('currentBill'),
};

const storageKey = 'resident-billing-records';
let records = loadRecords();

function loadRecords() {
  try {
    const savedRecords = window.localStorage.getItem(storageKey);
    return savedRecords ? JSON.parse(savedRecords) : [];
  } catch {
    return [];
  }
}

function saveRecords() {
  window.localStorage.setItem(storageKey, JSON.stringify(records));
}

function getFormValues() {
  const prevReading = Number(fields.previousReading?.value || 0);
  const presReading = Number(fields.presentReading?.value || 0);
  return {
    name: fields.name.value.trim(),
    street: fields.street.value.trim(),
    meterNo: fields.meterNo?.value.trim() || '',
    phase: fields.phase?.value.trim() || '',
    connectionDate: fields.connectionDate?.value || '',
    readingDate: fields.readingDate?.value || '',
    issueDate: fields.issueDate?.value || '',
    dueDate: fields.dueDate?.value || '',
    previousReading: prevReading,
    presentReading: presReading,
    unitsConsumed: presReading - prevReading,
    unitRate: Number(fields.unitRate?.value || 0),
    previousBill: 0,
    currentBill: Number(fields.currentBill?.value || 0),
  };
}

form.addEventListener('submit', (event) => {
  event.preventDefault();

  const values = getFormValues();
  if (!values.name || !values.street || !values.connectionDate) {
    return;
  }

  const record = { ...values, id: crypto.randomUUID(), createdAt: new Date().toISOString() };
  records = [record, ...records];
  saveRecords();

  postToServer(record).catch(() => {
    // silent fallback
  });

  form.reset();
  fields.name.focus();
});

clearStorageButton.addEventListener('click', () => {
  records = [];
  saveRecords();
  form.reset();
});

async function postToServer(record) {
  const res = await fetch('http://127.0.0.1:5000/api/records', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify(record),
  });

  if (!res.ok) {
    throw new Error('server error');
  }

  return res.json();
}

