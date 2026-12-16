import sys
import subprocess
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap
from sklearn.tree import DecisionTreeClassifier, plot_tree, export_text
from sklearn.metrics import accuracy_score, confusion_matrix
import streamlit as st

FEATURE_COLS = ["Години відпочинку", "Години навчання"]
TARGET_COL = "Здав контрольну"
LABEL_MAP = {0: "Ні", 1: "Так"}
CLASS_DISPLAY_MAP = {0: "Не здав", 1: "Здав"}

DEFAULT_RECORDS = [
    {"Години відпочинку": 8.0, "Години навчання": 0.5, "Здав контрольну": "Ні"},
    {"Години відпочинку": 6.5, "Години навчання": 1.0, "Здав контрольну": "Ні"},
    {"Години відпочинку": 5.0, "Години навчання": 2.0, "Здав контрольну": "Ні"},
    {"Години відпочинку": 2.0, "Години навчання": 2.0, "Здав контрольну": "Ні"},
    {"Години відпочинку": 4.0, "Години навчання": 4.0, "Здав контрольну": "Так"},
    {"Години відпочинку": 3.0, "Години навчання": 5.5, "Здав контрольну": "Так"},
    {"Години відпочинку": 2.5, "Години навчання": 6.0, "Здав контрольну": "Так"},
    {"Години відпочинку": 1.5, "Години навчання": 7.0, "Здав контрольну": "Так"},
]


def init_session_state():
    """Initialize session state with sample study/rest records."""
    if "records" not in st.session_state:
        st.session_state["records"] = [row.copy() for row in DEFAULT_RECORDS]
    if "editor_version" not in st.session_state:
        st.session_state["editor_version"] = 0


def build_dataframe(records):
    """Build a typed pandas DataFrame from user-entered records."""
    if not records:
        return pd.DataFrame({
            FEATURE_COLS[0]: pd.Series(dtype="float64"),
            FEATURE_COLS[1]: pd.Series(dtype="float64"),
            TARGET_COL: pd.Series(dtype="object"),
        })
    df = pd.DataFrame(records)
    df[FEATURE_COLS[0]] = df[FEATURE_COLS[0]].astype(float)
    df[FEATURE_COLS[1]] = df[FEATURE_COLS[1]].astype(float)
    df[TARGET_COL] = df[TARGET_COL].astype(str)
    return df


def sanitize_edited_dataframe(edited_df):
    """Normalize edited DataFrame values after inline additions or edits."""
    if edited_df is None or len(edited_df) == 0:
        return build_dataframe([])
    cleaned_df = edited_df.copy().reset_index(drop=True)
    cleaned_df[FEATURE_COLS[0]] = (
        pd.to_numeric(cleaned_df[FEATURE_COLS[0]], errors="coerce")
        .fillna(4.0)
        .clip(0.0, 24.0)
        .astype(float)
    )
    cleaned_df[FEATURE_COLS[1]] = (
        pd.to_numeric(cleaned_df[FEATURE_COLS[1]], errors="coerce")
        .fillna(3.5)
        .clip(0.0, 24.0)
        .astype(float)
    )
    cleaned_df[TARGET_COL] = (
        cleaned_df[TARGET_COL]
        .where(cleaned_df[TARGET_COL].isin(["Так", "Ні"]), "Так")
        .astype(str)
    )
    return cleaned_df


def train_decision_tree(df, criterion, max_depth, min_samples_split):
    """Train a DecisionTreeClassifier on the collected DataFrame."""
    X = df[FEATURE_COLS]
    y = (df[TARGET_COL] == "Так").astype(int)
    model = DecisionTreeClassifier(
        criterion=criterion,
        max_depth=max_depth,
        min_samples_split=min_samples_split,
        random_state=42,
    )
    model.fit(X, y)
    return model, X, y


def plot_decision_tree_diagram(model, class_names):
    """Render the trained decision tree diagram using matplotlib."""
    depth = model.get_depth()
    fig_width = max(8, min(16, 4 + depth * 2.5))
    fig_height = max(4.5, min(10, 3 + depth * 1.5))
    fig, ax = plt.subplots(figsize=(fig_width, fig_height))
    plot_tree(
        model,
        feature_names=FEATURE_COLS,
        class_names=class_names,
        filled=True,
        rounded=True,
        impurity=True,
        proportion=False,
        fontsize=9,
        ax=ax,
    )
    ax.set_title("Структура дерева прийняття рішень", fontsize=12, pad=12)
    plt.tight_layout()
    return fig


def plot_decision_regions(model, X, y, sample_point=None):
    """Plot 2D decision boundaries and training data points."""
    x_min = max(0.0, float(X[FEATURE_COLS[0]].min()) - 1.0)
    x_max = float(X[FEATURE_COLS[0]].max()) + 1.0
    y_min = max(0.0, float(X[FEATURE_COLS[1]].min()) - 1.0)
    y_max = float(X[FEATURE_COLS[1]].max()) + 1.0

    if sample_point is not None:
        x_max = max(x_max, sample_point[0] + 0.8)
        y_max = max(y_max, sample_point[1] + 0.8)

    fig, ax = plt.subplots(figsize=(7.5, 5))

    if len(model.classes_) == 2:
        xx, yy = np.meshgrid(
            np.linspace(x_min, x_max, 250),
            np.linspace(y_min, y_max, 250),
        )
        grid_df = pd.DataFrame(
            np.c_[xx.ravel(), yy.ravel()],
            columns=FEATURE_COLS,
        )
        zz = model.predict(grid_df).reshape(xx.shape)
        cmap_bg = ListedColormap(["#fee2e2", "#dcfce7"])
        ax.contourf(xx, yy, zz, levels=[-0.5, 0.5, 1.5], cmap=cmap_bg, alpha=0.8)

    mask_fail = y == 0
    mask_pass = y == 1

    if mask_fail.any():
        ax.scatter(
            X.loc[mask_fail, FEATURE_COLS[0]],
            X.loc[mask_fail, FEATURE_COLS[1]],
            c="#ef4444",
            edgecolors="#111827",
            s=80,
            label="Не здав (Ні)",
            zorder=3,
        )
    if mask_pass.any():
        ax.scatter(
            X.loc[mask_pass, FEATURE_COLS[0]],
            X.loc[mask_pass, FEATURE_COLS[1]],
            c="#22c55e",
            edgecolors="#111827",
            s=80,
            label="Здав (Так)",
            zorder=3,
        )

    if sample_point is not None:
        ax.scatter(
            [sample_point[0]],
            [sample_point[1]],
            c="#3b82f6",
            edgecolors="#ffffff",
            marker="*",
            s=220,
            label="Новий прогноз",
            zorder=4,
        )

    ax.set_xlim(x_min, x_max)
    ax.set_ylim(y_min, y_max)
    ax.set_xlabel(FEATURE_COLS[0])
    ax.set_ylabel(FEATURE_COLS[1])
    ax.set_title("Межі прийняття рішень моделі")
    ax.grid(True, linestyle="--", alpha=0.35)
    ax.legend(loc="best")
    plt.tight_layout()
    return fig


def explain_decision_path(model, sample_df):
    """Return human-readable tree decision steps for a single prediction."""
    tree = model.tree_
    node_indicator = model.decision_path(sample_df)
    node_ids = node_indicator.indices[node_indicator.indptr[0]:node_indicator.indptr[1]]
    steps = []

    for step_num, node_id in enumerate(node_ids, start=1):
        left_child = tree.children_left[node_id]
        right_child = tree.children_right[node_id]
        if left_child == right_child:
            break
        feat_idx = tree.feature[node_id]
        feat_name = FEATURE_COLS[feat_idx]
        threshold = tree.threshold[node_id]
        value = float(sample_df.iloc[0, feat_idx])
        relation = "<=" if value <= threshold else ">"
        steps.append(
            f"Крок {step_num}: **{feat_name}** = `{value:.2f}` {relation} `{threshold:.2f}`"
        )

    return steps


def render_data_entry_section():
    """Render form and controls for adding/removing arbitrary data rows."""
    st.subheader("📝 1. Введення даних (відпочинок, навчання, результат)")
    st.caption(
        "Додавайте довільну кількість рядків. Кожен запис автоматично потрапляє до таблиці `pandas.DataFrame`."
    )

    with st.form("add_record_form", clear_on_submit=False):
        col_rest, col_study, col_result, col_submit = st.columns([1.2, 1.2, 1.2, 1.0])
        with col_rest:
            rest_hours = st.number_input(
                "Години відпочинку",
                min_value=0.0,
                max_value=24.0,
                value=4.0,
                step=0.5,
                format="%.1f",
            )
        with col_study:
            study_hours = st.number_input(
                "Години навчання",
                min_value=0.0,
                max_value=24.0,
                value=3.5,
                step=0.5,
                format="%.1f",
            )
        with col_result:
            passed_label = st.selectbox(
                "Здав контрольну роботу?",
                options=["Так", "Ні"],
            )
        with col_submit:
            st.markdown("<div style='height: 28px;'></div>", unsafe_allow_html=True)
            submitted = st.form_submit_button("➕ Додати рядок", use_container_width=True)

        if submitted:
            st.session_state["records"].append({
                FEATURE_COLS[0]: float(rest_hours),
                FEATURE_COLS[1]: float(study_hours),
                TARGET_COL: passed_label,
            })
            st.session_state["editor_version"] += 1
            st.success(
                f"Додано рядок: відпочинок {rest_hours:.1f} год, навчання {study_hours:.1f} год → {passed_label}"
            )

    btn_col1, btn_col2, btn_col3, btn_col4 = st.columns([1.1, 1.1, 1.1, 1.7])
    with btn_col1:
        if st.button("📋 Завантажити приклад", use_container_width=True):
            st.session_state["records"] = [row.copy() for row in DEFAULT_RECORDS]
            st.session_state["editor_version"] += 1
            st.rerun()
    with btn_col2:
        if st.button("↩️ Видалити останній", use_container_width=True, disabled=not st.session_state["records"]):
            st.session_state["records"].pop()
            st.session_state["editor_version"] += 1
            st.rerun()
    with btn_col3:
        if st.button("🗑️ Очистити таблицю", use_container_width=True, disabled=not st.session_state["records"]):
            st.session_state["records"] = []
            st.session_state["editor_version"] += 1
            st.rerun()
    with btn_col4:
        if st.session_state["records"]:
            del_col_a, del_col_b = st.columns([2, 1.3])
            with del_col_a:
                idx_options = [
                    f"№{i + 1}: відп. {r[FEATURE_COLS[0]]:.1f}, навч. {r[FEATURE_COLS[1]]:.1f} → {r[TARGET_COL]}"
                    for i, r in enumerate(st.session_state["records"])
                ]
                selected_idx = st.selectbox(
                    "Видалити конкретний рядок:",
                    options=range(len(idx_options)),
                    format_func=lambda i: idx_options[i],
                    label_visibility="collapsed",
                )
            with del_col_b:
                if st.button("❌ Видалити", use_container_width=True):
                    st.session_state["records"].pop(selected_idx)
                    st.session_state["editor_version"] += 1
                    st.rerun()


def render_dataframe_section(df):
    """Display the editable pandas DataFrame with dynamic row controls and summary metrics."""
    st.markdown("---")
    st.subheader("📊 2. Таблиця даних (`pandas.DataFrame`)")

    metrics_placeholder = st.empty()

    bar_left, bar_right = st.columns([3.2, 1.3])
    with bar_left:
        st.caption(
            "Використовуйте кнопку **«+»** на панелі таблиці (поруч із `Show/hide columns`), "
            "щоб додавати рядки, або редагуйте клітинки напряму."
        )
    with bar_right:
        with st.popover("➕ Додати кількість рядків", use_container_width=True):
            rows_to_add = st.number_input(
                "Скільки рядків додати?",
                min_value=1,
                max_value=50,
                value=1,
                step=1,
                key="batch_rows_count",
            )
            batch_rest = st.number_input(
                "Години відпочинку",
                min_value=0.0,
                max_value=24.0,
                value=4.0,
                step=0.5,
                format="%.1f",
                key="batch_rest_hours",
            )
            batch_study = st.number_input(
                "Години навчання",
                min_value=0.0,
                max_value=24.0,
                value=3.5,
                step=0.5,
                format="%.1f",
                key="batch_study_hours",
            )
            batch_result = st.selectbox(
                "Здав контрольну роботу?",
                options=["Так", "Ні"],
                key="batch_passed_label",
            )
            if st.button("✅ Додати в таблицю", use_container_width=True, key="batch_add_btn"):
                for _ in range(int(rows_to_add)):
                    st.session_state["records"].append({
                        FEATURE_COLS[0]: float(batch_rest),
                        FEATURE_COLS[1]: float(batch_study),
                        TARGET_COL: batch_result,
                    })
                st.session_state["editor_version"] += 1
                st.rerun()

    edited_df = st.data_editor(
        df,
        num_rows="dynamic",
        use_container_width=True,
        hide_index=False,
        key=f"records_editor_{st.session_state['editor_version']}",
        column_config={
            FEATURE_COLS[0]: st.column_config.NumberColumn(
                FEATURE_COLS[0],
                min_value=0.0,
                max_value=24.0,
                step=0.5,
                format="%.1f",
                default=4.0,
                required=True,
            ),
            FEATURE_COLS[1]: st.column_config.NumberColumn(
                FEATURE_COLS[1],
                min_value=0.0,
                max_value=24.0,
                step=0.5,
                format="%.1f",
                default=3.5,
                required=True,
            ),
            TARGET_COL: st.column_config.SelectboxColumn(
                TARGET_COL,
                options=["Так", "Ні"],
                default="Так",
                required=True,
            ),
        },
    )

    cleaned_df = sanitize_edited_dataframe(edited_df)
    new_records = cleaned_df.to_dict("records")
    if new_records != st.session_state["records"]:
        st.session_state["records"] = new_records

    total_rows = len(cleaned_df)
    passed_count = int((cleaned_df[TARGET_COL] == "Так").sum()) if total_rows else 0
    failed_count = int((cleaned_df[TARGET_COL] == "Ні").sum()) if total_rows else 0

    with metrics_placeholder.container():
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Всього рядків", total_rows)
        m2.metric("Здали («Так»)", passed_count)
        m3.metric("Не здали («Ні»)", failed_count)
        m4.metric(
            "Сер. годин навчання",
            f"{cleaned_df[FEATURE_COLS[1]].mean():.1f}" if total_rows else "—",
        )

    if total_rows == 0:
        st.info("Таблиця порожня. Натисніть «+» у таблиці, «➕ Додати кількість рядків» або «Завантажити приклад».")
        return cleaned_df

    csv_bytes = cleaned_df.to_csv(index=False).encode("utf-8-sig")
    st.download_button(
        label="⬇️ Завантажити таблицю як CSV",
        data=csv_bytes,
        file_name="study_rest_control_work.csv",
        mime="text/csv",
    )

    return cleaned_df


def render_model_section(df, criterion, max_depth, min_samples_split):
    """Train the Decision Tree model on the DataFrame and display analysis + predictions."""
    st.markdown("---")
    st.subheader("🌳 3. Класифікаційна модель: Дерево прийняття рішень")

    if len(df) < 2:
        st.warning("Додайте щонайменше 2 рядки даних, щоб навчити дерево прийняття рішень.")
        return

    model, X, y = train_decision_tree(df, criterion, max_depth, min_samples_split)
    y_pred = model.predict(X)
    accuracy = accuracy_score(y, y_pred)
    present_class_names = [CLASS_DISPLAY_MAP[c] for c in model.classes_]

    if len(model.classes_) < 2:
        st.info(
            "Зараз у таблиці присутній лише один варіант результату. "
            "Додайте приклади як із «Так», так і з «Ні», щоб дерево навчилося розрізняти обидва класи."
        )

    c_stat1, c_stat2, c_stat3 = st.columns(3)
    c_stat1.metric("Точність на даних (Accuracy)", f"{accuracy * 100:.1f}%")
    c_stat2.metric("Глибина дерева", model.get_depth())
    c_stat3.metric("Кількість листків", model.get_n_leaves())

    st.markdown("#### 🔮 Перевірка моделі: інтерактивний прогноз")
    p_col1, p_col2, p_col3 = st.columns([1, 1, 1.4])
    with p_col1:
        test_rest = st.slider("Скільки годин відпочивали?", min_value=0.0, max_value=16.0, value=3.5, step=0.5)
    with p_col2:
        test_study = st.slider("Скільки годин навчались?", min_value=0.0, max_value=16.0, value=4.0, step=0.5)

    sample_df = pd.DataFrame([[test_rest, test_study]], columns=FEATURE_COLS)
    pred_class = int(model.predict(sample_df)[0])
    proba = model.predict_proba(sample_df)[0]

    with p_col3:
        if 1 in model.classes_:
            pass_prob = float(proba[list(model.classes_).index(1)])
        else:
            pass_prob = 0.0

        if pred_class == 1:
            st.success(f"### ✅ Прогноз: **Здасть контрольну**\nЙмовірність успіху: **{pass_prob * 100:.0f}%**")
        else:
            st.error(f"### ❌ Прогноз: **Не здасть контрольну**\nЙмовірність успіху: **{pass_prob * 100:.0f}%**")

    decision_steps = explain_decision_path(model, sample_df)
    if decision_steps:
        st.caption("Шлях прийняття рішення в дереві: " + " → ".join(decision_steps))

    col_left, col_right = st.columns(2)
    with col_left:
        st.markdown("#### 🌲 Схема дерева прийняття рішень")
        fig_tree = plot_decision_tree_diagram(model, present_class_names)
        st.pyplot(fig_tree)
        plt.close(fig_tree)

    with col_right:
        st.markdown("#### 🗺️ Області класифікації на площині")
        fig_region = plot_decision_regions(model, X, y, sample_point=(test_rest, test_study))
        st.pyplot(fig_region)
        plt.close(fig_region)

    with st.expander("📜 Текстові правила дерева та матриця помилок"):
        rules_text = export_text(model, feature_names=FEATURE_COLS, class_names=present_class_names)
        st.code(rules_text, language="text")

        cm = confusion_matrix(y, y_pred, labels=[0, 1])
        cm_df = pd.DataFrame(
            cm,
            index=["Факт: Не здав", "Факт: Здав"],
            columns=["Прогноз: Не здав", "Прогноз: Здав"],
        )
        st.markdown("**Матриця помилок (Confusion Matrix):**")
        st.dataframe(cm_df, use_container_width=True)


def run_streamlit_app():
    st.set_page_config(
        page_title="Дерево прийняття рішень — Проєкт №2",
        page_icon="🌳",
        layout="wide",
        initial_sidebar_state="expanded",
    )

    init_session_state()

    st.title("🌳 Дерево прийняття рішень: Відпочинок і Навчання")
    st.markdown(
        """
        Введіть довільну кількість власних прикладів того, скільки годин ви **відпочивали** та **навчались**,
        і чи вдалося **здати контрольну роботу**. Зібрані дані формують таблицю `pandas.DataFrame`,
        на якій навчається класифікаційна модель **Decision Tree** (`scikit-learn`).
        """
    )

    st.sidebar.header("⚙️ Параметри дерева рішень")
    criterion = st.sidebar.selectbox(
        "Критерій розбиття (criterion)",
        options=["gini", "entropy"],
        index=0,
        help="gini — індекс Джині; entropy — інформаційна ентропія",
    )
    limit_depth = st.sidebar.checkbox("Обмежити максимальну глибину", value=True)
    max_depth = None
    if limit_depth:
        max_depth = st.sidebar.slider("Максимальна глибина (max_depth)", min_value=1, max_value=10, value=3, step=1)

    min_samples_split = st.sidebar.slider(
        "Мін. зразків для розбиття (min_samples_split)",
        min_value=2,
        max_value=10,
        value=2,
        step=1,
    )

    st.sidebar.markdown("---")
    st.sidebar.subheader("ℹ️ Структура даних")
    st.sidebar.write(
        "• Ознаки (`X`): `Години відпочинку`, `Години навчання`\n"
        "• Ціль (`y`): `Здав контрольну` (`Так` / `Ні`)"
    )

    render_data_entry_section()
    df = build_dataframe(st.session_state["records"])
    df = render_dataframe_section(df)
    render_model_section(df, criterion, max_depth, min_samples_split)


if __name__ == "__main__":
    is_browser = "pyodide" in sys.modules
    is_streamlit = False
    try:
        is_streamlit = st.runtime.exists()
    except Exception:
        pass

    if is_streamlit or is_browser:
        run_streamlit_app()
    else:
        print("Запуск веб-інтерфейсу Streamlit...")
        try:
            subprocess.run([sys.executable, "-m", "streamlit", "run", __file__])
        except Exception:
            run_streamlit_app()
