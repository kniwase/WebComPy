from webcompy.components import ComponentContext, define_component
from webcompy.router import RouterContext
from webcompy.template import load_markdown_document

from ...components.docs_page import docs_page_template_with_demo


@define_component()
async def BasicFlowUiPage(context: ComponentContext[RouterContext]):
    doc = await load_markdown_document("documents/basic_flow_ui.md", copyable_code_blocks=True, heading_anchors=True)
    context.set_title(f"{doc.metadata['title']} - WebComPy Docs")
    return docs_page_template_with_demo(
        doc,
        context.props.path,
        demo_app="basic_flow_ui",
        demo_title="WebComPy Live Demo — Flow UI Basics",
        before_heading_id="next-steps",
    )
