use base64::Engine;

use base64::engine::general_purpose::STANDARD;

use serde_json::Value;

use tauri::State;

use crate::engine_runtime::EngineRuntime;

#[tauri::command]
pub async fn engine_health(runtime: State<'_, EngineRuntime>) -> Result<Value, String> {
    runtime
        .client()
        .get("/v1/health")
        .await
        .map_err(|error| error.to_string())
}

#[tauri::command]
pub async fn list_folders(runtime: State<'_, EngineRuntime>) -> Result<Value, String> {
    runtime
        .client()
        .get("/v1/folders")
        .await
        .map_err(|error| error.to_string())
}

#[tauri::command]
pub async fn start_indexing(
    runtime: State<'_, EngineRuntime>,
    request: Value,
) -> Result<Value, String> {
    runtime
        .client()
        .post("/v1/indexing", request)
        .await
        .map_err(|error| error.to_string())
}

#[tauri::command]
pub async fn get_indexing_job(
    runtime: State<'_, EngineRuntime>,
    job_id: String,
) -> Result<Value, String> {
    let path = format!("/v1/indexing/{}", job_id,);

    runtime
        .client()
        .get(&path)
        .await
        .map_err(|error| error.to_string())
}

#[tauri::command]
pub async fn cancel_indexing_job(
    runtime: State<'_, EngineRuntime>,
    job_id: String,
) -> Result<Value, String> {
    let path = format!("/v1/indexing/{}/cancel", job_id,);

    runtime
        .client()
        .post(&path, serde_json::json!({}))
        .await
        .map_err(|error| error.to_string())
}

#[tauri::command]
pub async fn search_images(
    runtime: State<'_, EngineRuntime>,
    query: Value,
) -> Result<Value, String> {
    runtime
        .client()
        .post("/v1/search", query)
        .await
        .map_err(|error| error.to_string())
}

#[tauri::command]
pub async fn delete_folder(
    runtime: State<'_, EngineRuntime>,
    folder_id: String,
) -> Result<Value, String> {
    let path = format!("/v1/folders/{}", folder_id,);

    runtime
        .client()
        .delete(&path)
        .await
        .map_err(|error| error.to_string())
}

#[tauri::command]
pub async fn image_preview(
    runtime: State<'_, EngineRuntime>,
    image_id: String,
) -> Result<String, String> {
    let path = format!("/v1/images/{}/preview", image_id,);

    let bytes = runtime
        .client()
        .get_bytes(&path)
        .await
        .map_err(|error| error.to_string())?;

    let encoded = STANDARD.encode(bytes);

    Ok(format!("data:image/webp;base64,{}", encoded))
}

#[tauri::command]
pub async fn query_image_preview(
    runtime: State<'_, EngineRuntime>,
    image_path: String,
) -> Result<Value, String> {
    runtime
        .client()
        .post(
            "/v1/images/query-preview",
            serde_json::json!({
                "imagePath":
                    image_path,
            }),
        )
        .await
        .map_err(|error| error.to_string())
}

#[tauri::command]
pub fn engine_port(runtime: State<'_, EngineRuntime>) -> u16 {
    runtime.port()
}
