use katana_render_runtime::renderer::NodeMermaidRenderer as Backend;
use katana_render_runtime::{NodeMermaidRenderer, RenderError, Renderer};
use std::{path::PathBuf, time::Duration};

#[test]
fn host_selects_the_renderer_through_the_public_krr_contract() {
    fn factory<T: Renderer>(new: fn(PathBuf, Duration) -> Result<T, RenderError>) {
        assert!(matches!(
            new(PathBuf::from("node"), Duration::from_secs(1)),
            Err(RenderError::InvalidInput(_))
        ));
    }

    factory::<Backend>(NodeMermaidRenderer::new);
}
