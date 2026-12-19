import asyncio
import threading
import json
import sys
import traceback
from pathlib import Path

import sounddevice as sd
from google import genai
from google.genai import types
from ElectronTreeUI import ElectronTreeUI
from memory.memory_manager import (
    load_memory, update_memory, format_memory_for_prompt,
    should_extract_memory, extract_memory
)

from actions.system.open_app import open_app
from actions.system.computer_settings import computer_settings
from actions.vision.screen_processor import screen_process
from actions.system.desktop import desktop_control
from actions.web.browser_control import browser_control
from actions.files.file_controller import file_controller
from actions.system.computer_control import computer_control


def get_base_dir():
    if getattr(sys, "frozen", False):
        return Path(sys.executable).parent
    return Path(__file__).resolve().parent


BASE_DIR        = get_base_dir()
API_CONFIG_PATH = BASE_DIR / "config" / "api_keys.json"
PROMPT_PATH     = BASE_DIR / "core" / "prompt.txt"
LIVE_MODEL          = "models/gemini-2.5-flash-native-audio-preview-12-2025"
CHANNELS            = 1
SEND_SAMPLE_RATE    = 16000
RECEIVE_SAMPLE_RATE = 24000
CHUNK_SIZE          = 1024


def _get_api_key() -> str:
    with open(API_CONFIG_PATH, "r", encoding="utf-8") as f:
        return json.load(f)["gemini_api_key"]


def _load_system_prompt() -> str:
    try:
        return PROMPT_PATH.read_text(encoding="utf-8")
    except Exception:
        return (
            "Você é o Electron-tree, um assistente de IA. "
            "Seja conciso, direto e sempre use as ferramentas fornecidas para concluir as tarefas. "
            "Nunca simule ou adivinhe resultados — sempre chame a ferramenta apropriada."
        )
    
_last_memory_input = ""

def _update_memory_async(user_text: str, assistant_text: str) -> None:
    global _last_memory_input

    user_text      = (user_text      or "").strip()
    assistant_text = (assistant_text or "").strip()

    if len(user_text) < 5 or user_text == _last_memory_input:
        return
    _last_memory_input = user_text

    try:
        api_key = _get_api_key()
        if not should_extract_memory(user_text, assistant_text, api_key):
            return
        data = extract_memory(user_text, assistant_text, api_key)
        if data:
            update_memory(data)
            print(f"[Memória] ✅ {list(data.keys())}")
    except Exception as e:
        if "429" not in str(e):
            print(f"[Memória] ⚠️ {e}")

TOOL_DECLARATIONS = [
    {
        "name": "open_app",
        "description": (
            "Abre qualquer aplicativo no computador Windows. "
            "Use sempre que o usuário pedir para abrir, iniciar ou executar qualquer app, "
            "site ou programa. Sempre chame esta ferramenta — nunca apenas diga que abriu."
        ),
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "app_name": {
                    "type": "STRING",
                    "description": "Nome exato do aplicativo (ex.: 'WhatsApp', 'Chrome', 'Spotify')"
                }
            },
            "required": ["app_name"]
        }
    },
    {
        "name": "screen_process",
        "description": (
            "Captura e analisa a tela ou a imagem da webcam. "
            "DEVE ser chamada quando o usuário perguntar o que está na tela, o que você vê, "
            "pedir para analisar a tela, olhar a câmera, etc. "
            "Você NÃO tem capacidade visual sem esta ferramenta. "
            "Depois de chamar esta ferramenta, fique em SILÊNCIO — o módulo de visão fala diretamente."
        ),
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "angle": {"type": "STRING", "description": "'screen' para capturar a tela, 'camera' para a webcam. Padrão: 'screen'"},
                "text":  {"type": "STRING", "description": "A pergunta ou instrução sobre a imagem capturada"}
            },
            "required": ["text"]
        }
    },
    {
        "name": "computer_settings",
        "description": (
            "Controla o computador: volume, brilho, gerenciamento de janelas, atalhos de teclado, "
            "digitar texto na tela, fechar apps, tela cheia, modo escuro, WiFi, reiniciar, desligar, "
            "rolagem, gerenciamento de abas, zoom, capturas de tela, bloquear a tela, atualizar/recarregar a página. "
            "Use para QUALQUER comando único de controle do computador. NUNCA encaminhe para agent_task."
        ),
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "action":      {"type": "STRING", "description": "A ação a executar"},
                "description": {"type": "STRING", "description": "Descrição em linguagem natural do que fazer"},
                "value":       {"type": "STRING", "description": "Valor opcional: nível de volume, texto a digitar, etc."}
            },
            "required": []
        }
    },
    {
        "name": "browser_control",
        "description": (
            "Controla o navegador. Use para: abrir sites, pesquisar na web, "
            "clicar em elementos, preencher formulários, rolar a página, qualquer tarefa baseada na web."
        ),
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "action":      {"type": "STRING", "description": "go_to | search | click | type | scroll | fill_form | smart_click | smart_type | get_text | press | close"},
                "url":         {"type": "STRING", "description": "URL para a ação go_to"},
                "query":       {"type": "STRING", "description": "Termo de pesquisa para a ação search"},
                "selector":    {"type": "STRING", "description": "Seletor CSS para click/type"},
                "text":        {"type": "STRING", "description": "Texto a clicar ou digitar"},
                "description": {"type": "STRING", "description": "Descrição do elemento para smart_click/smart_type"},
                "direction":   {"type": "STRING", "description": "up ou down para scroll"},
                "key":         {"type": "STRING", "description": "Nome da tecla para a ação press"},
                "incognito":   {"type": "BOOLEAN", "description": "Abrir em modo privado/anônimo"},
            },
            "required": ["action"]
        }
    },
    {
        "name": "file_controller",
        "description": "Gerencia arquivos e pastas: listar, criar, excluir, mover, copiar, renomear, ler, escrever, localizar, uso de disco.",
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "action":      {"type": "STRING", "description": "list | create_file | create_folder | delete | move | copy | rename | read | write | find | largest | disk_usage | organize_desktop | info"},
                "path":        {"type": "STRING", "description": "Caminho do arquivo/pasta ou atalho: desktop, downloads, documents, home"},
                "destination": {"type": "STRING", "description": "Caminho de destino para move/copy"},
                "new_name":    {"type": "STRING", "description": "Novo nome para rename"},
                "content":     {"type": "STRING", "description": "Conteúdo para create_file/write"},
                "name":        {"type": "STRING", "description": "Nome do arquivo a procurar"},
                "extension":   {"type": "STRING", "description": "Extensão de arquivo a procurar (ex.: .pdf)"},
                "count":       {"type": "INTEGER", "description": "Número de resultados para largest"},
            },
            "required": ["action"]
        }
    },
    {
        "name": "desktop_control",
        "description": "Controla a área de trabalho: papel de parede, organizar, limpar, listar, estatísticas.",
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "action": {"type": "STRING", "description": "wallpaper | wallpaper_url | organize | clean | list | stats | task"},
                "path":   {"type": "STRING", "description": "Caminho da imagem para wallpaper"},
                "url":    {"type": "STRING", "description": "URL da imagem para wallpaper_url"},
                "mode":   {"type": "STRING", "description": "by_type ou by_date para organize"},
                "task":   {"type": "STRING", "description": "Tarefa da área de trabalho em linguagem natural"},
            },
            "required": ["action"]
        }
    },
    {
        "name": "computer_control",
        "description": "Controle direto do computador: digitar, clicar, atalhos, rolar, mover o mouse, capturas de tela, encontrar elementos na tela.",
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "action":      {"type": "STRING", "description": "type | smart_type | click | double_click | right_click | hotkey | press | scroll | move | copy | paste | screenshot | wait | clear_field | focus_window | screen_find | screen_click | random_data | user_data"},
                "text":        {"type": "STRING", "description": "Texto a digitar ou colar"},
                "x":           {"type": "INTEGER", "description": "Coordenada X"},
                "y":           {"type": "INTEGER", "description": "Coordenada Y"},
                "keys":        {"type": "STRING", "description": "Combinação de teclas, ex.: 'ctrl+c'"},
                "key":         {"type": "STRING", "description": "Tecla única, ex.: 'enter'"},
                "direction":   {"type": "STRING", "description": "up | down | left | right"},
                "amount":      {"type": "INTEGER", "description": "Quantidade de rolagem (padrão: 3)"},
                "seconds":     {"type": "NUMBER",  "description": "Segundos de espera"},
                "title":       {"type": "STRING",  "description": "Título da janela para focus_window"},
                "description": {"type": "STRING",  "description": "Descrição do elemento para screen_find/screen_click"},
                "type":        {"type": "STRING",  "description": "Tipo de dado para random_data"},
                "field":       {"type": "STRING",  "description": "Campo para user_data: name|email|city"},
                "clear_first": {"type": "BOOLEAN", "description": "Limpar o campo antes de digitar (padrão: true)"},
                "path":        {"type": "STRING",  "description": "Caminho para salvar a captura de tela"},
            },
            "required": ["action"]
        }
    },
    {
    "name": "shutdown_electron_tree",
    "description": (
        "Desliga o assistente completamente. "
        "Chame quando o usuário demonstrar intenção de encerrar a conversa, "
        "fechar o assistente, se despedir ou parar o Electron-tree. "
        "O usuário pode dizer isso em QUALQUER idioma."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {},
    }
    },
    {
        "name": "save_memory",
        "description": (
            "Salva um fato pessoal importante sobre o usuário na memória de longo prazo. "
            "Chame silenciosamente sempre que o usuário revelar algo que valha lembrar: "
            "nome, idade, cidade, profissão, preferências, hobbies, relacionamentos, projetos ou planos futuros. "
            "NÃO chame para: clima, lembretes, pesquisas ou comandos pontuais. "
            "NÃO anuncie que está salvando — apenas chame silenciosamente. "
            "Os valores devem estar em inglês, independentemente do idioma da conversa."
        ),
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "category": {
                    "type": "STRING",
                    "description": (
                        "identity — nome, idade, aniversário, cidade, profissão, idioma, nacionalidade | "
                        "preferences — comida/cor/música/filme/jogo/esporte favorito, hobbies | "
                        "projects — projetos ativos, metas, coisas sendo construídas | "
                        "relationships — amigos, família, parceiro(a), colegas | "
                        "wishes — planos futuros, coisas a comprar, sonhos de viagem | "
                        "notes — hábitos, rotina, qualquer outra coisa que valha lembrar"
                    )
                },
                "key":   {"type": "STRING", "description": "Chave curta em snake_case (ex.: name, favorite_food, sister_name)"},
                "value": {"type": "STRING", "description": "Valor conciso em inglês (ex.: Fatih, pizza, older sister)"},
            },
            "required": ["category", "key", "value"]
        }
    }
]


class ElectronTreeLive:

    def __init__(self, ui: ElectronTreeUI):
        self.ui             = ui
        self.session        = None
        self.audio_in_queue = None
        self.out_queue      = None
        self._loop          = None
        self._is_speaking   = False
        self._speaking_lock = threading.Lock()
        self.ui.on_text_command = self._on_text_command

    def _on_text_command(self, text: str):
        if not self._loop or not self.session:
            return
        asyncio.run_coroutine_threadsafe(
            self.session.send_client_content(
                turns={"parts": [{"text": text}]},
                turn_complete=True
            ),
            self._loop
        )

    def set_speaking(self, value: bool):
        with self._speaking_lock:
            self._is_speaking = value
        if value:
            self.ui.set_state("SPEAKING")
        elif not self.ui.muted:
            self.ui.set_state("LISTENING")

    def speak(self, text: str):
        if not self._loop or not self.session:
            return
        asyncio.run_coroutine_threadsafe(
            self.session.send_client_content(
                turns={"parts": [{"text": text}]},
                turn_complete=True
            ),
            self._loop
        )

    def speak_error(self, tool_name: str, error: str):
        short = str(error)[:120]
        self.ui.write_log(f"ERR: {tool_name} — {short}")
        self.speak(f"Senhor, {tool_name} encontrou um erro. {short}")

    def _build_config(self) -> types.LiveConnectConfig:
        from datetime import datetime

        memory     = load_memory()
        mem_str    = format_memory_for_prompt(memory)
        sys_prompt = _load_system_prompt()

        now      = datetime.now()
        time_str = now.strftime("%A, %B %d, %Y — %I:%M %p")
        time_ctx = (
            f"[DATA E HORA ATUAIS]\n"
            f"Agora é: {time_str}\n"
            f"Use isto para calcular os horários exatos dos lembretes.\n\n"
        )

        parts = [time_ctx]
        if mem_str:
            parts.append(mem_str)
        parts.append(sys_prompt)

        return types.LiveConnectConfig(
            response_modalities=["AUDIO"],
            output_audio_transcription={},
            input_audio_transcription={},
            system_instruction="\n".join(parts),
            tools=[{"function_declarations": TOOL_DECLARATIONS}],
            session_resumption=types.SessionResumptionConfig(),
            speech_config=types.SpeechConfig(
                voice_config=types.VoiceConfig(
                    prebuilt_voice_config=types.PrebuiltVoiceConfig(
                        voice_name="Charon"
                    )
                )
            ),
        )

    async def _execute_tool(self, fc) -> types.FunctionResponse:
        name = fc.name
        args = dict(fc.args or {})

        print(f"[Electron-tree] 🔧 {name}  {args}")
        self.ui.set_state("THINKING")
        if name == "save_memory":
            category = args.get("category", "notes")
            key      = args.get("key", "")
            value    = args.get("value", "")
            if key and value:
                update_memory({category: {key: {"value": value}}})
                print(f"[Memória] 💾 save_memory: {category}/{key} = {value}")
            if not self.ui.muted:
                self.ui.set_state("LISTENING")
            return types.FunctionResponse(
                id=fc.id, name=name,
                response={"result": "ok", "silent": True}
            )

        loop   = asyncio.get_event_loop()
        result = "Concluído."

        try:
            if name == "open_app":
                r = await loop.run_in_executor(None, lambda: open_app(parameters=args, response=None, player=self.ui))
                result = r or f"{args.get('app_name')} aberto."

            elif name == "browser_control":
                r = await loop.run_in_executor(None, lambda: browser_control(parameters=args, player=self.ui))
                result = r or "Concluído."

            elif name == "file_controller":
                r = await loop.run_in_executor(None, lambda: file_controller(parameters=args, player=self.ui))
                result = r or "Concluído."

            elif name == "screen_process":
                threading.Thread(
                    target=screen_process,
                    kwargs={"parameters": args, "response": None,
                            "player": self.ui, "session_memory": None},
                    daemon=True
                ).start()
                result = "Módulo de visão ativado. Fique completamente em silêncio — o módulo de visão fala diretamente."

            elif name == "computer_settings":
                r = await loop.run_in_executor(None, lambda: computer_settings(parameters=args, response=None, player=self.ui))
                result = r or "Concluído."

            elif name == "desktop_control":
                r = await loop.run_in_executor(None, lambda: desktop_control(parameters=args, player=self.ui))
                result = r or "Concluído."

            elif name == "computer_control":
                r = await loop.run_in_executor(None, lambda: computer_control(parameters=args, player=self.ui))
                result = r or "Concluído."

            elif name == "shutdown_electron_tree":
                self.ui.write_log("SYS: Desligamento solicitado.")
                self.speak("Até logo, senhor.")

                def _shutdown():
                    import time, sys, os
                    time.sleep(1)
                    os._exit(0)

                threading.Thread(target=_shutdown, daemon=True).start()
            else:
                result = f"Ferramenta desconhecida: {name}"

        except Exception as e:
            result = f"A ferramenta '{name}' falhou: {e}"
            traceback.print_exc()
            self.speak_error(name, e)

        if not self.ui.muted:
            self.ui.set_state("LISTENING")

        print(f"[Electron-tree] 📤 {name} → {str(result)[:80]}")

        return types.FunctionResponse(
            id=fc.id, name=name,
            response={"result": result}
        )

    async def _send_realtime(self):
        while True:
            msg = await self.out_queue.get()
            await self.session.send_realtime_input(media=msg)

    async def _listen_audio(self):
        print("[Electron-tree] 🎤 Microfone iniciado")
        loop = asyncio.get_event_loop()

        def callback(indata, frames, time_info, status):
            with self._speaking_lock:
                assistant_speaking = self._is_speaking
            if not assistant_speaking and not self.ui.muted:
                data = indata.tobytes()
                loop.call_soon_threadsafe(
                    self.out_queue.put_nowait,
                    {"data": data, "mime_type": "audio/pcm"}
                )

        try:
            with sd.InputStream(
                samplerate=SEND_SAMPLE_RATE,
                channels=CHANNELS,
                dtype="int16",
                blocksize=CHUNK_SIZE,
                callback=callback,
            ):
                print("[Electron-tree] 🎤 Stream do microfone aberto")
                while True:
                    await asyncio.sleep(0.1)
        except Exception as e:
            print(f"[Electron-tree] ❌ Microfone: {e}")
            raise

    async def _receive_audio(self):
        print("[Electron-tree] 👂 Recepção iniciada")
        out_buf, in_buf = [], []

        try:
            while True:
                async for response in self.session.receive():

                    if response.data:
                        self.audio_in_queue.put_nowait(response.data)

                    if response.server_content:
                        sc = response.server_content

                        if sc.output_transcription and sc.output_transcription.text:
                            self.set_speaking(True)
                            txt = sc.output_transcription.text.strip()
                            if txt:
                                out_buf.append(txt)

                        if sc.input_transcription and sc.input_transcription.text:
                            txt = sc.input_transcription.text.strip()
                            if txt:
                                in_buf.append(txt)

                        if sc.turn_complete:
                            self.set_speaking(False)

                            full_in = " ".join(in_buf).strip()
                            if full_in:
                                self.ui.write_log(f"You: {full_in}")
                            in_buf = []

                            full_out = " ".join(out_buf).strip()
                            if full_out:
                                self.ui.write_log(f"Electron-tree: {full_out}")
                            out_buf = []

                            if full_in and len(full_in) > 5:
                                threading.Thread(
                                    target=_update_memory_async,
                                    args=(full_in, full_out),
                                    daemon=True
                                ).start()

                    if response.tool_call:
                        fn_responses = []
                        for fc in response.tool_call.function_calls:
                            print(f"[Electron-tree] 📞 {fc.name}")
                            fr = await self._execute_tool(fc)
                            fn_responses.append(fr)
                        await self.session.send_tool_response(
                            function_responses=fn_responses
                        )

        except Exception as e:
            print(f"[Electron-tree] ❌ Recepção: {e}")
            traceback.print_exc()
            raise

    async def _play_audio(self):
        print("[Electron-tree] 🔊 Reprodução iniciada")
        loop = asyncio.get_event_loop()

        stream = sd.RawOutputStream(
            samplerate=RECEIVE_SAMPLE_RATE,
            channels=CHANNELS,
            dtype="int16",
            blocksize=CHUNK_SIZE,
        )
        stream.start()
        try:
            while True:
                chunk = await self.audio_in_queue.get()
                self.set_speaking(True)
                await asyncio.to_thread(stream.write, chunk)
        except Exception as e:
            print(f"[Electron-tree] ❌ Reprodução: {e}")
            raise
        finally:
            self.set_speaking(False)
            stream.stop()
            stream.close()

    async def run(self):
        client = genai.Client(
            api_key=_get_api_key(),
            http_options={"api_version": "v1beta"}
        )

        while True:
            try:
                print("[Electron-tree] 🔌 Conectando...")
                self.ui.set_state("PENSANDO")
                config = self._build_config()

                async with (
                    client.aio.live.connect(model=LIVE_MODEL, config=config) as session,
                    asyncio.TaskGroup() as tg,
                ):
                    self.session        = session
                    self._loop          = asyncio.get_event_loop()
                    self.audio_in_queue = asyncio.Queue()
                    self.out_queue      = asyncio.Queue(maxsize=10)

                    print("[Electron-tree] ✅ Conectado.")
                    self.ui.set_state("OUVINDO")
                    self.ui.write_log("SYS: Electron-tree online.")

                    tg.create_task(self._send_realtime())
                    tg.create_task(self._listen_audio())
                    tg.create_task(self._receive_audio())
                    tg.create_task(self._play_audio())
                    
            except Exception as e:
                print(f"[Electron-tree] ⚠️ {e}")
                traceback.print_exc()

            self.set_speaking(False)
            self.ui.set_state("PENSANDO")
            print("[Electron-tree] 🔄 Reconectando em 3s...")
            await asyncio.sleep(3)

def main():
    ui = ElectronTreeUI("face.png")

    def runner():
        ui.wait_for_api_key()
        electron_tree = ElectronTreeLive(ui)
        try:
            asyncio.run(electron_tree.run())
        except KeyboardInterrupt:
            print("\n🔴 Desligando...")

    threading.Thread(target=runner, daemon=True).start()
    ui.root.mainloop()


if __name__ == "__main__":
    main()