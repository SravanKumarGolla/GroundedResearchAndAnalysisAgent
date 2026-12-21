"""Shared interaction styles for the Streamlit pages."""
import streamlit as st


def _toggle_menu():
    st.session_state.compact_menu = not st.session_state.get("compact_menu", False)


def navigation_menu(links, current):
    compact = st.session_state.get("compact_menu", False)
    st.html("""
    <style>
    .stApp {
        --nav-size: NAV_SIZE;
        --nav-bg: light-dark(#f5f8f8, #1c2426);
    }
    .stApp header[data-testid="stHeader"] { left:var(--nav-size); width:auto; right:0; }
    .stMain { padding-left: var(--nav-size); }
    .stApp .st-key-workspace_nav {
        position: fixed;
        inset: 0 auto 0 0;
        z-index: 1000;
        width: var(--nav-size);
        height: 100dvh;
        padding: 1.2rem .75rem 5rem;
        overflow-y: auto;
        background: var(--nav-bg);
        border-right: 1px solid rgba(125,145,155,.22);
        gap: .4rem;
    }
    .nav-heading {
        display:flex; align-items:center; gap:.8rem;
        padding:0 .25rem 1.25rem; font-weight:650; line-height:1.3;
    }
    .nav-heading b {
        background:#106c67; color:white; border-radius:.65rem;
        display:grid; place-items:center; width:2.25rem; height:2.25rem;
        flex-shrink:0; letter-spacing:.03em; font-size:.85rem;
    }
    .st-key-workspace_nav a, .st-key-menu_toggle button {
        min-height:3rem; border-radius:.65rem; padding:.6rem .75rem;
        justify-content:flex-start; gap:.75rem;
    }
    .st-key-workspace_nav a p { font-weight:550; line-height:1.3; }
    .st-key-current_section a {
        background:rgba(32,184,170,.17);
        box-shadow:inset 3px 0 #20B8AA;
    }
    .st-key-workspace_nav a:hover, .st-key-menu_toggle button:hover {
        background:rgba(32,184,170,.12);
    }
    .st-key-workspace_nav .st-key-menu_toggle {
        position:fixed; bottom:0; left:0; padding:.75rem;
        background:var(--nav-bg);
        border-top:1px solid rgba(125,145,155,.22);
        width:var(--nav-size);
    }
    @media (max-width: 760px) {
        .stApp { --nav-size:4.75rem; }
        .stApp header[data-testid="stHeader"] { left:NAV_SIZE; }
        .stApp .stMainBlockContainer { padding-inline:1rem; }
        .stApp .st-key-workspace_nav, .st-key-workspace_nav .st-key-menu_toggle {
            width:NAV_SIZE; max-width:90vw;
        }
    }
    COMPACT_RULES
    </style>
    """.replace("NAV_SIZE", "4.75rem" if compact else "17rem").replace("COMPACT_RULES", """
    .st-key-workspace_nav a p, .st-key-menu_toggle button p, .nav-heading span {
        position:absolute; width:1px; height:1px; overflow:hidden; clip-path:inset(50%);
    }
    .st-key-workspace_nav a, .st-key-menu_toggle button, .nav-heading {
        justify-content:center; gap:0; padding-inline:0;
    }
    """ if compact else ""))
    with st.container(key="workspace_nav"):
        st.html('<div class="nav-heading"><b>AIR</b><span>Agentic Insurance<br>Recommendation RAG</span></div>')
        for i, link in enumerate(links):
            with st.container(key="current_section" if link.title == current.title else f"section_{i}"):
                st.page_link(link, label=link.title, icon=link.icon, use_container_width=True,
                             help=link.title if compact else None)
        st.button("Expand navigation" if compact else "Collapse navigation",
                  icon=":material/keyboard_double_arrow_right:" if compact else ":material/keyboard_double_arrow_left:",
                  key="menu_toggle", type="tertiary", on_click=_toggle_menu,
                  use_container_width=True, help="Expand navigation" if compact else None)


def apply_focus_style():
    st.html("""
    <style>
    .stApp {
        --review-focus: #20B8AA;
        --review-ring: 0 0 0 3px rgba(32, 184, 170, 0.22);
    }
    .renewal-purpose {
        border-left: 4px solid var(--review-focus);
        background: rgba(32, 184, 170, .09);
        border-radius: 0 .55rem .55rem 0;
        padding: .8rem 1rem;
        line-height: 1.6;
    }
    .renewal-highlights {
        display: flex;
        flex-wrap: wrap;
        gap: .6rem;
    }
    .renewal-highlights > span {
        --accent: #e49b28;
        padding: .32rem .8rem;
        border-radius: .55rem;
        font-size: .95rem;
        background: color-mix(in srgb, var(--accent) 15%, transparent);
        border: 1px solid color-mix(in srgb, var(--accent) 55%, transparent);
    }
    .renewal-highlights > .peril { --accent: var(--review-focus); }
    .st-key-guidance_button button {
        border-color: var(--review-focus);
        background: rgba(32, 184, 170, .14);
        color: inherit;
    }
    .st-key-guidance_button button p { font-weight: 650; }
    .st-key-guidance_button button:hover { background: rgba(32, 184, 170, .25); }
    /* Keep the selected tab distinct from hover and keyboard focus. */
    .stApp .stTabs [role="tablist"] {
        gap: .45rem;
        padding: .25rem;
        overflow-x: auto;
    }
    .stApp .stTabs [role="tab"] {
        flex: 0 0 auto;
        min-height: 44px;
        height: auto;
        padding: .55rem clamp(.75rem, 2vw, 1.25rem);
        border: 1px solid rgba(120, 145, 150, .42);
        border-radius: .65rem;
        background: rgba(120, 145, 150, .07);
        color: inherit;
        cursor: pointer;
        font-weight: 500;
    }
    .stApp .stTabs [role="tab"] p {
        color: inherit;
        font-size: .98rem;
        font-weight: inherit;
        white-space: nowrap;
    }
    .stApp .stTabs [role="tab"][aria-selected="false"]:hover {
        background: rgba(32, 184, 170, .14);
        border-color: var(--review-focus);
    }
    .stApp .stTabs [role="tab"][aria-selected="true"] {
        color: white;
        background: #106c67;
        border-color: #106c67;
        font-weight: 700;
    }
    .stApp .stTabs :is([data-baseweb="tab-highlight"], [data-baseweb="tab-border"]) {
        display: none;
    }
    /* Paint the field wrapper, leaving validation errors visible. */
    .stApp :is(
        [data-testid="stSelectbox"] :has(> input),
        [data-baseweb="select"] > div:first-child,
        [data-baseweb="input"],
        [data-baseweb="textarea"],
        [data-testid="stTextAreaRootElement"],
        [data-testid="stTextInputRootElement"],
        [data-testid="stNumberInputContainer"],
        [data-testid="stChatInput"],
        [data-testid="stFileUploaderDropzone"]
    ):is(:focus-within, [data-focus-within], :has(> input[aria-expanded="true"])):not([data-invalid], :has([aria-invalid="true"])) {
        border-color: var(--review-focus) !important;
        box-shadow: var(--review-ring) !important;
    }
    /* Buttons, navigation, option labels and slider handles. */
    .stApp :is(button, summary, a, [role="tab"], [role="slider"]):focus-visible,
    .stApp :is([data-testid="stRadioOption"], [data-testid="stCheckbox"] label,
               [data-testid="stSlider"] [data-focused]):focus-within {
        outline: 1px solid var(--review-focus) !important;
        outline-offset: 1px;
        box-shadow: var(--review-ring) !important;
    }
    </style>
    """)
