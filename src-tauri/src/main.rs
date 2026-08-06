// Prevents additional console window on Windows in release, DO NOT REMOVE!!
#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

mod python;

use std::{convert::Infallible, error::Error};

use pyo3::wrap_pymodule;
use pytauri::standalone::{PythonInterpreterBuilder, PythonScript};

use sushi_lib::ext_mod;

use crate::python::resolve_python_environment;

fn main() -> Result<Infallible, Box<dyn Error>> {
    let py_env = resolve_python_environment()?;

    // 👉 Equivalent to `python -m sushi`,
    // i.e, run the `src-tauri/python/sushi/__main__.py`
    let py_script = PythonScript::Module("sushi".into());

    // 👉 `ext_mod` is your extension module, we export it from memory,
    // so you don't need to compile it into a binary file (.pyd/.so).
    let builder =
        PythonInterpreterBuilder::new(py_env, py_script, |py| wrap_pymodule!(ext_mod)(py));
    let interpreter = builder.build()?;

    let exit_code = interpreter.run();
    std::process::exit(exit_code);
}
