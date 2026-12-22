from playwright.sync_api import Page, expect


def test_select_identity_start_send_and_see_fake_reply(page: Page, chat_server):
    page.goto(chat_server)
    page.get_by_label("Usuário demonstrativo").select_option(label="Microempreendedor A")
    page.get_by_role("button", name="Nova conversa").click()
    page.get_by_label("Mensagem").fill("Preciso organizar meu caixa")
    page.get_by_role("button", name="Enviar").click()
    expect(page.get_by_text("Resposta simulada: Preciso organizar meu caixa")).to_be_visible()
