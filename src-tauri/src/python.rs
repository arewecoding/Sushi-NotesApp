use std::{env::var, error::Error, path::PathBuf};

use pytauri::standalone::{dunce::simplified, PythonInterpreterEnv};
use tauri::utils::platform::resource_dir;

use sushi_lib::tauri_generate_context;

pub fn resolve_python_environment() -> Result<PythonInterpreterEnv<'static>, Box<dyn Error>> {
    if cfg!(dev) {
        let venv_dir = var("VIRTUAL_ENV").map_err(|err| {
            format!(
                "The app is running in Tauri development mode; activate the Python virtual \
                 environment or set VIRTUAL_ENV: {err}",
            )
        })?;
        return Ok(PythonInterpreterEnv::Venv(PathBuf::from(venv_dir).into()));
    }

    let context = tauri_generate_context();
    let resources = resource_dir(context.package_info(), &tauri::Env::default())
        .map_err(|err| format!("failed to get resource directory: {err}"))?;
    let resources = simplified(&resources).to_owned();
    Ok(PythonInterpreterEnv::Standalone(resources.into()))
}
