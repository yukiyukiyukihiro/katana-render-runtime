#[path = "assets_compat/drawio_index.rs"]
mod drawio_index;
#[path = "assets_compat/zenuml_index.rs"]
mod zenuml_index;

#[test]
fn drawio_and_mathjax_names_refer_to_the_published_renderer_metadata() {
    use katana_render_drawio::markdown::runtime_assets as drawio;
    use katana_render_mathjax::markdown::mathjax_renderer as mathjax;
    use katana_render_runtime::markdown::runtime_assets as krr;

    // 利用側の公開名と参照先だけを検査し、配布ファイルの検証は各描画モジュールに任せる。
    assert_eq!(krr::DRAWIO_JS_VERSION, drawio::DRAWIO_JS_VERSION);
    assert_eq!(krr::DRAWIO_JS_CHECKSUM, drawio::DRAWIO_JS_CHECKSUM);
    assert_eq!(krr::DRAWIO_DOWNLOAD_URL, drawio::DRAWIO_DOWNLOAD_URL);
    assert_eq!(krr::MATHJAX_JS_VERSION, mathjax::MATHJAX_RUNTIME_VERSION);
    assert_eq!(krr::MATHJAX_JS_CHECKSUM, mathjax::MATHJAX_RUNTIME_CHECKSUM);
    assert_eq!(
        krr::MATHJAX_DOWNLOAD_URL,
        mathjax::MATHJAX_RUNTIME_DOWNLOAD_URL
    );
}

#[test]
fn mermaid_and_zenuml_names_refer_to_the_published_renderer_metadata() {
    use katana_render_mermaid::markdown::runtime_assets as mermaid;
    use katana_render_runtime::markdown::runtime_assets as krr;

    assert_eq!(krr::MERMAID_JS_VERSION, mermaid::MERMAID_JS_VERSION);
    assert_eq!(krr::MERMAID_JS_CHECKSUM, mermaid::MERMAID_JS_CHECKSUM);
    assert_eq!(krr::MERMAID_DOWNLOAD_URL, mermaid::MERMAID_DOWNLOAD_URL);
    assert_eq!(
        krr::MERMAID_ZENUML_JS_VERSION,
        mermaid::MERMAID_ZENUML_JS_VERSION
    );
    assert_eq!(
        krr::MERMAID_ZENUML_JS_CHECKSUM,
        mermaid::MERMAID_ZENUML_JS_CHECKSUM
    );
    assert_eq!(
        krr::MERMAID_ZENUML_DOWNLOAD_URL,
        mermaid::MERMAID_ZENUML_DOWNLOAD_URL
    );
    assert_eq!(krr::ZENUML_CORE_JS_VERSION, mermaid::ZENUML_CORE_JS_VERSION);
    assert_eq!(
        krr::ZENUML_CORE_JS_CHECKSUM,
        mermaid::ZENUML_CORE_JS_CHECKSUM
    );
    assert_eq!(
        krr::ZENUML_CORE_DOWNLOAD_URL,
        mermaid::ZENUML_CORE_DOWNLOAD_URL
    );
}

#[test]
fn published_drawio_assets_match_the_runtime_asset_surface() {
    assert_eq!(
        katana_render_runtime_assets::DRAWIO_RUNTIME_BROTLI,
        katana_render_drawio_assets::DRAWIO_RUNTIME_BROTLI
    );
    assert_eq!(
        katana_render_runtime_assets::DRAWIO_ARISTA_RESOURCES_BROTLI,
        katana_render_drawio_assets::DRAWIO_ARISTA_RESOURCES_BROTLI
    );
    assert_eq!(
        katana_render_runtime_assets::DRAWIO_ARISTA_RESOURCES_INDEX,
        katana_render_drawio_assets::DRAWIO_ARISTA_RESOURCES_INDEX
    );
    assert_eq!(
        katana_render_runtime_assets::DRAWIO_ARISTA_RESOURCES_UNCOMPRESSED_LENGTH,
        katana_render_drawio_assets::DRAWIO_ARISTA_RESOURCES_UNCOMPRESSED_LENGTH
    );
}
