use reqwest::{Client, Method, StatusCode};

use serde_json::Value;

use std::env;
use std::time::Duration;

use thiserror::Error;

const DEFAULT_ENGINE_URL: &str = "http://127.0.0.1:8765";

#[derive(Debug, Error)]
pub enum EngineClientError {
    #[error("LOCAL_SEARCH_API_TOKEN no está configurado")]
    MissingToken,

    #[error("No se pudo crear el cliente HTTP: {0}")]
    ClientBuild(String),

    #[error("No se pudo contactar con el engine local: {0}")]
    Request(String),

    #[error("El engine respondió HTTP {status}: {body}")]
    Http { status: u16, body: String },

    #[error("La respuesta del engine no contiene JSON válido: {0}")]
    InvalidJson(String),
}

#[derive(Clone)]
pub struct EngineClient {
    client: Client,
    base_url: String,
    token: String,
}

impl EngineClient {
    pub fn from_environment() -> Result<Self, EngineClientError> {
        let token =
            env::var("LOCAL_SEARCH_API_TOKEN").map_err(|_| EngineClientError::MissingToken)?;

        let token = token.trim().to_owned();

        if token.is_empty() {
            return Err(EngineClientError::MissingToken);
        }

        let host = env::var("LOCAL_SEARCH_HOST").unwrap_or_else(|_| "127.0.0.1".to_owned());

        let port = env::var("LOCAL_SEARCH_PORT").unwrap_or_else(|_| "8765".to_owned());

        let base_url = format!("http://{}:{}", host.trim(), port.trim(),);

        Self::new(base_url, token)
    }

    pub fn new(base_url: String, token: String) -> Result<Self, EngineClientError> {
        if !base_url.starts_with(DEFAULT_ENGINE_URL) {
            return Err(EngineClientError::ClientBuild(format!(
                "Endpoint local no permitido: {}",
                base_url
            )));
        }

        let client = Client::builder()
            .connect_timeout(Duration::from_secs(5))
            .timeout(Duration::from_secs(60))
            .build()
            .map_err(|error| EngineClientError::ClientBuild(error.to_string()))?;

        Ok(Self {
            client,
            base_url,
            token,
        })
    }

    pub async fn get(&self, path: &str) -> Result<Value, EngineClientError> {
        self.request(Method::GET, path, None).await
    }

    pub async fn get_bytes(&self, path: &str) -> Result<Vec<u8>, EngineClientError> {
        let url = self.build_url(path)?;

        let response = self
            .client
            .get(url)
            .header("X-Local-Search-Token", &self.token)
            .send()
            .await
            .map_err(|error| EngineClientError::Request(error.to_string()))?;

        let status = response.status();

        if status != StatusCode::OK {
            let body = response
                .text()
                .await
                .unwrap_or_else(|_| "Respuesta sin cuerpo".to_owned());

            return Err(EngineClientError::Http {
                status: status.as_u16(),
                body,
            });
        }

        let bytes = response
            .bytes()
            .await
            .map_err(|error| EngineClientError::Request(error.to_string()))?;

        Ok(bytes.to_vec())
    }

    pub async fn post(&self, path: &str, body: Value) -> Result<Value, EngineClientError> {
        self.request(Method::POST, path, Some(body)).await
    }

    pub async fn delete(&self, path: &str) -> Result<Value, EngineClientError> {
        self.request(Method::DELETE, path, None).await
    }

    fn build_url(&self, path: &str) -> Result<String, EngineClientError> {
        if !path.starts_with('/') {
            return Err(EngineClientError::Request(
                "La ruta HTTP debe comenzar por /".to_owned(),
            ));
        }

        Ok(format!("{}{}", self.base_url, path,))
    }

    async fn request(
        &self,
        method: Method,
        path: &str,
        body: Option<Value>,
    ) -> Result<Value, EngineClientError> {
        let url = self.build_url(path)?;

        let mut request = self
            .client
            .request(method, url)
            .header("X-Local-Search-Token", &self.token);

        if let Some(payload) = body {
            request = request.json(&payload);
        }

        let response = request
            .send()
            .await
            .map_err(|error| EngineClientError::Request(error.to_string()))?;

        let status = response.status();

        let text = response
            .text()
            .await
            .map_err(|error| EngineClientError::Request(error.to_string()))?;

        if status != StatusCode::OK && status != StatusCode::ACCEPTED {
            return Err(EngineClientError::Http {
                status: status.as_u16(),
                body: text,
            });
        }

        serde_json::from_str(&text)
            .map_err(|error| EngineClientError::InvalidJson(error.to_string()))
    }
}
