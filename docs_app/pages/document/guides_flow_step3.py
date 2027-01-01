from webcompy.components import ComponentContext, define_component
from webcompy.router import RouterContext
from webcompy.template import load_markdown_document

from ...components.demo_display import DemoDisplay
from ...components.docs_page import docs_page_template


@define_component()
async def GuidesFlowStep3Page(context: ComponentContext[RouterContext]):
    doc = await load_markdown_document(
        "documents/guides_flow_step3.md", copyable_code_blocks=True, heading_anchors=True
    )
    context.set_title(f"{doc.metadata['title']} - WebComPy Docs")
    return docs_page_template(
        doc,
        context.props.path,
        extra_content=DemoDisplay(
            title="Flow Step 3 Live Demo",
            app_name="flow_tutorial/step3",
            demo_path="/_demos/flow_tutorial/step3/app.py",
        ),
    )
