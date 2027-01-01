from webcompy.components import ComponentContext, define_component
from webcompy.router import RouterContext
from webcompy.template import load_markdown_document

from ...components.docs_page import docs_page_template_with_demo


@define_component()
async def MigrationFromStreamlitPage(context: ComponentContext[RouterContext]):
    doc = await load_markdown_document(
        "documents/migration_from_streamlit.md", copyable_code_blocks=True, heading_anchors=True
    )
    context.set_title(f"{doc.metadata['title']} - WebComPy Docs")
    return docs_page_template_with_demo(
        doc,
        context.props.path,
        demo_app="migration_flow",
        demo_title="WebComPy Live Demo — Flow UI Explorer",
        before_heading_id="streamlit-to-webcompyflow-mapping",
    )
