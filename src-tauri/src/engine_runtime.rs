use std::{
    fs,
    net::{Ipv4Addr, TcpListener},
    path::{Path, PathBuf},
    sync::{
        atomic::{AtomicBool, Ordering},
        Arc, Mutex,
    },
    time::{Duration, Instant},
};

use tauri::{path::BaseDirectory, App, Manager};

use tauri_plugin_shell::{
    process::{CommandChild, CommandEvent},
    ShellExt,
};

use thiserror::Error;

use uuid::Uuid;

use crate::engine_client::{EngineClient, EngineClientError};

const SIDECAR_NAME: &str = "local-vision-engine";

const STARTUP_TIMEOUT: Duration = Duration::from_secs(45);

const SHUTDOWN_TIMEOUT: Duration = Duration::from_secs(8);

const POLL_INTERVAL: Duration = Duration::from_millis(200);

#[derive(Debug, Error)]
pub enum EngineRuntimeError {
    #[error("No se pudo acceder a una ruta de Tauri: {0}")]
    Tauri(#[from] tauri::Error),

    #[error("Error del sistema de archivos: {0}")]
    Io(#[from] std::io::Error),

    #[error("No se pudo preparar el sidecar: {0}")]
    Shell(#[from] tauri_plugin_shell::Error),

    #[error("No se pudo crear el cliente del engine: {0}")]
    Client(#[from] EngineClientError),

    #[error("No existe el recurso requerido: {0}")]
    MissingResource(PathBuf),

    #[error("El engine local no quedó disponible dentro del tiempo límite.")]
    StartupTimeout,
}

pub struct EngineRuntime {
    client: EngineClient,

    child: Mutex<Option<CommandChild>>,

    terminated: Arc<AtomicBool>,

    port: u16,
}

impl EngineRuntime {
    pub fn start(app: &mut App) -> Result<Self, EngineRuntimeError> {
        let port = reserve_local_port()?;

        let token = generate_token();

        let data_dir = app.path().app_local_data_dir()?;

        fs::create_dir_all(&data_dir)?;

        let image_model = resolve_resource(app, "models/clip-vit-b32/vision_model_quantized.onnx")?;

        let text_model = resolve_resource(app, "models/clip-vit-b32/text_model_quantized.onnx")?;

        let tokenizer = resolve_resource(app, "models/clip-vit-b32/tokenizer.json")?;

        let base_url = format!("http://127.0.0.1:{port}");

        let client = EngineClient::new(base_url, token.clone())?;

        let port_string = port.to_string();

        let data_dir_string = path_to_string(&data_dir);

        let image_model_string = path_to_string(&image_model);

        let text_model_string = path_to_string(&text_model);

        let tokenizer_string = path_to_string(&tokenizer);

        let command = app
            .shell()
            .sidecar(SIDECAR_NAME)?
            .env("LOCAL_SEARCH_API_TOKEN", &token)
            .args([
                "--host",
                "127.0.0.1",
                "--port",
                &port_string,
                "--data-dir",
                &data_dir_string,
                "--image-model",
                &image_model_string,
                "--text-model",
                &text_model_string,
                "--tokenizer",
                &tokenizer_string,
                "--embedding-dimensions",
                "512",
                "--runtime-provider",
                "auto",
                "--batch-size",
                "32",
                "--log-level",
                "INFO",
            ]);

        let (mut events, child) = command.spawn()?;

        let terminated = Arc::new(AtomicBool::new(false));

        let event_terminated = Arc::clone(&terminated);

        tauri::async_runtime::spawn(async move {
            while let Some(event) = events.recv().await {
                match event {
                    CommandEvent::Stderr(bytes) => {
                        let message = String::from_utf8_lossy(&bytes);

                        eprintln!("[engine] {}", message.trim());
                    }

                    CommandEvent::Terminated(payload) => {
                        event_terminated.store(true, Ordering::Release);

                        eprintln!("[engine] proceso terminado: {:?}", payload);
                    }

                    CommandEvent::Error(message) => {
                        eprintln!("[engine] error de proceso: {}", message);
                    }

                    _ => {}
                }
            }
        });

        if let Err(error) = tauri::async_runtime::block_on(wait_until_ready(&client)) {
            let _ = child.kill();

            return Err(error);
        }

        Ok(Self {
            client,
            child: Mutex::new(Some(child)),
            terminated,
            port,
        })
    }

    pub fn client(&self) -> &EngineClient {
        &self.client
    }

    pub fn port(&self) -> u16 {
        self.port
    }

    pub async fn shutdown(&self) {
        if self.terminated.load(Ordering::Acquire) {
            self.clear_child();

            return;
        }

        if let Err(error) = self
            .client
            .post("/v1/system/shutdown", serde_json::json!({}))
            .await
        {
            eprintln!(
                "No se pudo solicitar el apagado limpio del engine: {}",
                error
            );
        }

        let started = Instant::now();

        while started.elapsed() < SHUTDOWN_TIMEOUT {
            if self.terminated.load(Ordering::Acquire) {
                self.clear_child();

                return;
            }

            async_sleep(POLL_INTERVAL).await;
        }

        eprintln!("El engine no terminó dentro del tiempo límite.");

        self.force_stop_launcher();
    }

    fn clear_child(&self) {
        let mut guard = match self.child.lock() {
            Ok(guard) => guard,

            Err(poisoned) => poisoned.into_inner(),
        };

        guard.take();
    }

    fn force_stop_launcher(&self) {
        let mut guard = match self.child.lock() {
            Ok(guard) => guard,

            Err(poisoned) => poisoned.into_inner(),
        };

        let Some(child) = guard.take() else {
            return;
        };

        if let Err(error) = child.kill() {
            eprintln!("No se pudo detener el launcher del engine: {}", error);
        }
    }
}

fn reserve_local_port() -> Result<u16, std::io::Error> {
    let listener = TcpListener::bind((Ipv4Addr::LOCALHOST, 0))?;

    let port = listener.local_addr()?.port();

    drop(listener);

    Ok(port)
}

fn generate_token() -> String {
    format!("{}{}", Uuid::new_v4().simple(), Uuid::new_v4().simple(),)
}

fn resolve_resource(app: &App, relative_path: &str) -> Result<PathBuf, EngineRuntimeError> {
    let path = app.path().resolve(relative_path, BaseDirectory::Resource)?;

    if !path.is_file() {
        return Err(EngineRuntimeError::MissingResource(path));
    }

    Ok(path)
}

fn path_to_string(path: &Path) -> String {
    path.to_string_lossy().into_owned()
}

async fn wait_until_ready(client: &EngineClient) -> Result<(), EngineRuntimeError> {
    let started = Instant::now();

    loop {
        if client.get("/v1/health").await.is_ok() {
            return Ok(());
        }

        if started.elapsed() >= STARTUP_TIMEOUT {
            return Err(EngineRuntimeError::StartupTimeout);
        }

        async_sleep(POLL_INTERVAL).await;
    }
}

async fn async_sleep(duration: Duration) {
    tauri::async_runtime::spawn_blocking(move || {
        std::thread::sleep(duration);
    })
    .await
    .expect("No se pudo completar la espera del runtime");
}
