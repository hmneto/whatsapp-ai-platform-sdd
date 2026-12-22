import pytest
from playwright.sync_api import Page, expect

pytestmark = pytest.mark.e2e


def test_switch_identity_and_resume_conversation(page: Page, chat_server):
    page.goto(chat_server)
    page.get_by_label("Usuário demonstrativo").select_option(label="Microempreendedor A")
    page.get_by_role("button", name="Nova conversa").click()
    conversation_id = page.get_by_label("Conversas").input_value()
    page.get_by_label("Mensagem").fill("histórico persistente")
    page.get_by_role("button", name="Enviar").click()
    expect(page.get_by_text("Resposta simulada: histórico persistente")).to_be_visible()
    page.get_by_label("Usuário demonstrativo").select_option(label="Microempreendedor B")
    expect(page.get_by_label("Conversas").locator(f"option[value='{conversation_id}']")).to_have_count(0)
    page.get_by_label("Usuário demonstrativo").select_option(label="Microempreendedor A")
    expect(page.get_by_label("Conversas").locator(f"option[value='{conversation_id}']")).to_have_count(1)
    page.reload()
    page.get_by_label("Usuário demonstrativo").select_option(label="Microempreendedor A")
    expect(page.get_by_text("Resposta simulada: histórico persistente")).to_be_visible()
