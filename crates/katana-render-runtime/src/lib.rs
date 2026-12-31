//! KatanAの描画機能を従来の公開経路で提供する。
//!
//! 各描画機能と共通契約は公開済みの所有crateから取り込む。
//! Markdownの解析、文書のエクスポート、ビューアは呼び出し側が担当する。

#[cfg(feature = "embedded-v8")]
pub mod markdown;
pub mod renderer;

#[cfg(feature = "embedded-v8")]
pub use katana_render_html::{Handle, Node, NodeData, RcDom, SerializableHandle, WeakHandle};
#[cfg(feature = "embedded-v8")]
pub use markdown::plantuml_renderer::{
    PLANTUML_DOWNLOAD_URL, PLANTUML_JAR_CHECKSUM, PLANTUML_JAR_VERSION, PlantUmlThemeCatalog,
};
#[cfg(feature = "node-mermaid")]
pub use renderer::NodeMermaidRenderer;
pub use renderer::{
    DiagramKind, RenderConfig, RenderContext, RenderDiagnostics, RenderError, RenderInput,
    RenderKind, RenderOutput, RenderPolicy, RenderThemeMode, RenderThemeSnapshot, Renderer,
    RendererProfile, RuntimeVersion,
};
#[cfg(feature = "embedded-v8")]
pub use renderer::{
    DrawioRenderer, HTML_BROWSER_MAX_SOURCE_BYTES, HtmlArtifactError, HtmlArtifactProvenance,
    HtmlArtifactStore, HtmlBrowserError, HtmlBrowserFrame, HtmlBrowserInput, HtmlBrowserNavigation,
    HtmlBrowserNavigationEvent, HtmlBrowserOrigin, HtmlBrowserOverflowPolicy,
    HtmlBrowserPixelFormat, HtmlBrowserScrollMetrics, HtmlBrowserSession, HtmlBrowserSessionState,
    HtmlBrowserSource, HtmlBrowserViewport, HtmlFrameArtifact, HtmlRenderInput, HtmlRenderOutput,
    HtmlRenderer, HtmlRuntime, HtmlRuntimeError, HtmlRuntimeSession, MathJaxRenderer,
    MermaidRenderer, PlantUmlRenderer, RuntimePathResolver,
};
