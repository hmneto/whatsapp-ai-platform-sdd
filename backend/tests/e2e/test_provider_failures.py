import pytest
from playwright.sync_api import Page, expect

pytestmark = pytest.mark.e2e


@pytest.mark.parametrize("message", ["[fake:error] falhar", "[fake:timeout] expirar"])
def test_provider_failure_is_visible_and_history_is_preserved(page: Page, chat_server, message):
    page.goto(chat_server)
    page.get_by_label("Usuário demonstrativo").select_option(label="Microempreendedor A")
    page.get_by_role("button", name="Nova conversa").click()
    page.get_by_label("Mensagem").fill(message)
    page.get_by_role("button", name="Enviar").click()
    expect(page.get_by_role("status")).to_contain_text("Não foi possível concluir")
    expect(page.get_by_text(message)).to_be_visible()
    expect(page.get_by_text(f"Resposta simulada: {message}")).to_have_count(0)
