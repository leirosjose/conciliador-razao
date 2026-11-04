"""O ZIP de "Baixar todos (ZIP)" sai com o cabecalho HTTP.

O streamlit 1.58 serve o download passando pelo SEU middleware de gzip. Com o starlette 1.9.0 esse middleware deixa de
enviar o cabecalho (`http.response.start`) das respostas que nao comprime, como `application/zip`: o servidor responde
500 e o navegador recebe o arquivo sem nome (Download canceled / nome = hash). O requirements.txt pina o starlette no
combo testado; este teste roda a resposta pelo middleware REAL e falha se a instalacao voltar a ter o defeito.
Sem navegador, sem servidor, sem rede: so as mensagens ASGI."""
import asyncio

import pytest
from starlette.responses import Response
from streamlit.web.server.starlette.starlette_gzip_middleware import SelectiveGZipMiddleware


def _mensagens_da_resposta(tipo: str, aceita_gzip: bool) -> list[dict]:
    async def rota(scope, receive, send):
        await Response(b"PK" + b"x" * 4000, media_type=tipo,
                       headers={"Content-Disposition": 'attachment; filename="conferencias.zip"'})(scope, receive, send)

    enviadas: list[dict] = []

    async def send(mensagem):
        enviadas.append(mensagem)

    async def receive():
        return {"type": "http.request", "body": b"", "more_body": False}

    cabecalhos = [(b"accept-encoding", b"gzip, deflate")] if aceita_gzip else []
    scope = {"type": "http", "method": "GET", "path": "/media/0123abcd.zip", "headers": cabecalhos, "query_string": b""}
    asyncio.run(SelectiveGZipMiddleware(rota)(scope, receive, send))
    return enviadas


@pytest.mark.parametrize("aceita_gzip", [True, False], ids=["com_gzip", "sem_gzip"])
def test_zip_do_download_sai_com_o_cabecalho_antes_do_corpo(aceita_gzip):
    enviadas = _mensagens_da_resposta("application/zip", aceita_gzip)
    assert [m["type"] for m in enviadas] == ["http.response.start", "http.response.body"]
    assert enviadas[0]["status"] == 200
    assert (b"content-disposition", b'attachment; filename="conferencias.zip"') in enviadas[0]["headers"]
