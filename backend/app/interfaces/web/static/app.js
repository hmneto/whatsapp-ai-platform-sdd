const userSelect = document.querySelector('#demo-user');
const conversationSelect = document.querySelector('#conversation-list');
const messagesElement = document.querySelector('#messages');
const form = document.querySelector('#message-form');
const input = document.querySelector('#message-input');
const statusElement = document.querySelector('#status');
let activeConversation = null;

function headers() {
  return {'Content-Type': 'application/json', 'X-Demo-User-Id': userSelect.value};
}

async function api(path, options = {}) {
  const response = await fetch(path, { ...options, headers: { ...headers(), ...(options.headers || {}) } });
  const payload = await response.json().catch(() => ({}));
  if (!response.ok) throw Object.assign(new Error(payload.detail?.message || 'Não foi possível concluir a operação.'), {status: response.status});
  return payload;
}

function renderMessages(items) {
  messagesElement.replaceChildren();
  for (const item of items) {
    const article = document.createElement('article');
    article.className = `message ${item.role}`;
    const label = document.createElement('strong');
    label.textContent = item.role === 'user' ? 'Você' : 'Assistente';
    const body = document.createElement('p');
    body.textContent = item.content;
    article.append(label, body);
    messagesElement.append(article);
  }
}

async function reloadConversations(selectId = null) {
  const data = await api('/api/conversations');
  conversationSelect.replaceChildren();
  for (const item of data.items) {
    const option = document.createElement('option');
    option.value = item.id;
    option.textContent = new Date(item.created_at).toLocaleString('pt-BR');
    conversationSelect.append(option);
  }
  if (selectId) conversationSelect.value = selectId;
  activeConversation = conversationSelect.value || null;
  if (activeConversation) await loadMessages();
  else renderMessages([]);
}

async function loadMessages() {
  if (!activeConversation) return;
  const data = await api(`/api/conversations/${activeConversation}/messages`);
  renderMessages(data.items);
}

async function loadUsers() {
  const response = await fetch('/api/demo-users');
  const data = await response.json();
  for (const user of data.items) {
    const option = document.createElement('option');
    option.value = user.id;
    option.textContent = user.display_name;
    userSelect.append(option);
  }
  await reloadConversations();
}

userSelect.addEventListener('change', () => reloadConversations().catch(showError));
conversationSelect.addEventListener('change', () => { activeConversation = conversationSelect.value; loadMessages().catch(showError); });
document.querySelector('#new-conversation').addEventListener('click', async () => {
  try {
    const conversation = await api('/api/conversations', {method: 'POST'});
    await reloadConversations(conversation.id);
    statusElement.textContent = '';
  } catch (error) { showError(error); }
});
form.addEventListener('submit', async (event) => {
  event.preventDefault();
  if (!activeConversation) { statusElement.textContent = 'Inicie uma conversa primeiro.'; return; }
  const content = input.value;
  const button = form.querySelector('button');
  button.disabled = true;
  try {
    await api(`/api/conversations/${activeConversation}/messages`, {method: 'POST', body: JSON.stringify({content})});
    input.value = '';
    await loadMessages();
    statusElement.textContent = '';
  } catch (error) {
    if (error.status !== 409) await loadMessages().catch(() => {});
    statusElement.textContent = error.status === 409 ? 'Já existe uma resposta sendo gerada nesta conversa. Tente novamente.' : error.message;
  } finally { button.disabled = false; }
});

function showError(error) { statusElement.textContent = error.message; }
loadUsers().catch(showError);
