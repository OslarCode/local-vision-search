use base64::Engine;

use base64::engine::general_purpose::STANDARD;

use serde_json::Value;

use tauri::State;

use crate::engine_client::EngineClient;

#[tauri::command]
pub async fn engine_health(engine: State<'_, EngineClient>) -> Result<Value, String> {
    engine
        .get("/v1/health")
        .await
        .map_err(|error| error.to_string())
}

#[tauri::command]
pub async fn list_folders(engine: State<'_, EngineClient>) -> Result<Value, String> {
    engine
        .get("/v1/folders")
        .await
        .map_err(|error| error.to_string())
}

#[tauri::command]
pub async fn start_indexing(
    engine: State<'_, EngineClient>,
    request: Value,
) -> Result<Value, String> {
    engine
        .post("/v1/indexing", request)
        .await
        .map_err(|error| error.to_string())
}

#[tauri::command]
pub async fn get_indexing_job(
    engine: State<'_, EngineClient>,
    job_id: String,
) -> Result<Value, String> {
    let path = format!("/v1/indexing/{}", job_id,);

    engine.get(&path).await.map_err(|error| error.to_string())
}

#[tauri::command]
pub async fn cancel_indexing_job(
    engine: State<'_, EngineClient>,
    job_id: String,
) -> Result<Value, String> {
    let path = format!("/v1/indexing/{}/cancel", job_id,);

    engine
        .post(&path, serde_json::json!({}))
        .await
        .map_err(|error| error.to_string())
}

#[tauri::command]
pub async fn search_images(engine: State<'_, EngineClient>, query: Value) -> Result<Value, String> {
    engine
        .post("/v1/search", query)
        .await
        .map_err(|error| error.to_string())
}

#[tauri::command]
pub async fn delete_folder(
    engine: State<'_, EngineClient>,
    folder_id: String,
) -> Result<Value, String> {
    let path = format!("/v1/folders/{}", folder_id,);

    engine
        .delete(&path)
        .await
        .map_err(|error| error.to_string())
}

#[tauri::command]
pub async fn image_preview(
    engine: State<'_, EngineClient>,
    image_id: String,
) -> Result<String, String> {
    let path = format!("/v1/images/{}/preview", image_id,);

    let bytes = engine
        .get_bytes(&path)
        .await
        .map_err(|error| error.to_string())?;

    let encoded = STANDARD.encode(bytes);

    Ok(format!("data:image/webp;base64,{}", encoded))
}

#[tauri::command]
pub async fn query_image_preview(
    engine: State<'_, EngineClient>,
    image_path: String,
) -> Result<Value, String> {
    engine
        .post(
            "/v1/images/query-preview",
            serde_json::json!({
                "imagePath": image_path,
            }),
        )
        .await
        .map_err(|error| error.to_string())
}
