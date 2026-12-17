import os
import sys
import cv2
import numpy as np

try:
    import streamlit as st
except ImportError:
    st = None


def resolve_image_path(image_path="figures.png"):
    """Resolve the path to figures.png across local CLI, repo root, and Stlite."""
    candidates = [
        image_path,
        os.path.join(os.path.dirname(os.path.abspath(__file__)), image_path),
        os.path.join("python", image_path),
    ]
    for path in candidates:
        if os.path.exists(path):
            return path
    raise FileNotFoundError(f"Не вдалося знайти зображення '{image_path}'.")


def load_image_bgr(image_path):
    """Load an image in BGR format safely, supporting Unicode paths on Windows."""
    resolved_path = resolve_image_path(image_path)
    data = np.fromfile(resolved_path, dtype=np.uint8)
    image = cv2.imdecode(data, cv2.IMREAD_COLOR)
    if image is None:
        image = cv2.imread(resolved_path, cv2.IMREAD_COLOR)
    if image is None:
        raise ValueError(f"Не вдалося прочитати зображення '{resolved_path}'.")
    return image


def count_figures(image_path="figures.png", threshold1=50, threshold2=150):
    """Count geometric figures using Canny edge detection and external contours.

    Returns:
        tuple: (count, gray, blurred, edges, result)
    """
    image_bgr = load_image_bgr(image_path)
    gray = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2GRAY)
    blurred = cv2.GaussianBlur(gray, (5, 5), 0)
    edges = cv2.Canny(blurred, threshold1, threshold2)

    contours_data = cv2.findContours(edges, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    contours = contours_data[-2]
    filtered_contours = [c for c in contours if cv2.contourArea(c) > 50]

    result = image_bgr.copy()
    cv2.drawContours(result, filtered_contours, -1, (0, 255, 0), 3)

    return len(filtered_contours), gray, blurred, edges, result


def run_streamlit_app():
    """Render the Streamlit interface for Canny-based figure counting."""
    st.set_page_config(
        page_title="OpenCV — Підрахунок фігур (Canny)",
        page_icon="🔷",
        layout="wide",
        initial_sidebar_state="expanded",
    )

    st.title("🔷 Підрахунок геометричних фігур (OpenCV + Canny)")
    st.markdown(
        """
        Інтерактивний застосунок комп'ютерного зору на базі **OpenCV** для підрахунку кількості
        геометричних фігур на зображенні `figures.png` за допомогою детектора меж **Canny**
        та пошуку зовнішніх контурів.
        """
    )

    st.sidebar.header("⚙️ Параметри детектора Canny")
    threshold1 = st.sidebar.slider(
        "Threshold 1 (нижній поріг)",
        min_value=0,
        max_value=255,
        value=50,
        step=1,
    )
    threshold2 = st.sidebar.slider(
        "Threshold 2 (верхній поріг)",
        min_value=0,
        max_value=255,
        value=150,
        step=1,
    )
    st.sidebar.markdown("---")
    st.sidebar.caption(
        "Алгоритм обробки: відтінки сірого → фільтр Гауса `(5×5)` → Canny → "
        "зовнішні контури (`RETR_EXTERNAL`) з фільтром площі `contourArea > 50`."
    )

    try:
        original_bgr = load_image_bgr("figures.png")
        figure_count, gray, blurred, edges, result_bgr = count_figures(
            "figures.png",
            threshold1=threshold1,
            threshold2=threshold2,
        )
    except Exception as exc:
        st.error(f"Помилка обробки зображення: {exc}")
        return

    original_rgb = cv2.cvtColor(original_bgr, cv2.COLOR_BGR2RGB)
    result_rgb = cv2.cvtColor(result_bgr, cv2.COLOR_BGR2RGB)

    st.metric(
        label="Загальна кількість знайдених фігур",
        value=figure_count,
    )

    tab_result, tab_steps = st.tabs(["🖼️ Результат", "🔬 Етапи обробки"])

    with tab_result:
        col_orig, col_res = st.columns(2)
        with col_orig:
            st.markdown("#### Оригінальне зображення")
            st.image(original_rgb, caption="figures.png", use_container_width=True)
        with col_res:
            st.markdown("#### Знайдені фігури (контури)")
            st.image(
                result_rgb,
                caption=f"Знайдено фігур: {figure_count} (Canny: {threshold1}, {threshold2})",
                use_container_width=True,
            )

    with tab_steps:
        st.caption("Послідовність перетворень: відтінки сірого → розмиття Гауса → межі Canny → виділені контури")
        col1, col2, col3, col4 = st.columns(4)
        with col1:
            st.markdown("**1. Відтінки сірого**")
            st.image(gray, caption="gray (cvtColor)", use_container_width=True)
        with col2:
            st.markdown("**2. Розмиття Гауса**")
            st.image(blurred, caption="blurred (GaussianBlur)", use_container_width=True)
        with col3:
            st.markdown("**3. Межі Canny**")
            st.image(edges, caption=f"edges ({threshold1}, {threshold2})", use_container_width=True)
        with col4:
            st.markdown("**4. Виділені контури**")
            st.image(result_rgb, caption="result (drawContours)", use_container_width=True)


def run_cli():
    """Run figure counting from the command line and print the result."""
    figure_count, _, _, _, _ = count_figures("figures.png", threshold1=50, threshold2=150)
    print(f"Знайдено геометричних фігур на figures.png: {figure_count}")
    print("Для запуску веб-інтерфейсу виконайте: streamlit run p3.py")


if __name__ == "__main__":
    is_browser = "pyodide" in sys.modules
    is_streamlit = False
    if st is not None:
        try:
            is_streamlit = st.runtime.exists()
        except Exception:
            is_streamlit = False

    if (is_streamlit or is_browser) and st is not None:
        run_streamlit_app()
    else:
        run_cli()
