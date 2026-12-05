# Created using Gemini

import re
from typing import Literal
import matplotlib.pyplot as plt
import matplotlib.ticker as mtick
import pandas as pd


def plot_actual_vs_budget(
    df: pd.DataFrame,
    in_or_out: str,
    L1: str,
    abs_value: bool = False,
    L2_mode: Literal["combined", "separate", "none"] = "combined",
    xlim: tuple[float | int | None, float | int | None] | None = None,
    ax: plt.Axes | None = None,
    save_path: str | None = None,
):
  """Plot Actual and Budget series over time for an L1 grouping and its L2 subcategories."""
  if L2_mode not in {"combined", "separate", "none"}:
    raise ValueError(
        f"Invalid L2_mode='{L2_mode}'. Choose from 'combined', 'separate', or"
        " 'none'."
    )

  if ax is not None and L2_mode == "separate":
    raise ValueError(
        "Cannot use L2_mode='separate' when passing a single external `ax`."
    )

  if xlim is not None and (not isinstance(xlim, tuple) or len(xlim) != 2):
    raise ValueError("`xlim` must be a `(left, right)` tuple or `None`.")

  subset = df[(df["InOrOut"] == in_or_out) & (df["L1"] == L1)].copy()
  if subset.empty:
    available = df[["InOrOut", "L1"]].drop_duplicates().to_dict("records")
    raise ValueError(
        f"No data found for InOrOut='{in_or_out}' and L1='{L1}'. "
        f"Check valid combinations (e.g., {available[:5]}...)."
    )

  pattern = re.compile(r"^(Actual|Budget)_(\d{4})$")
  existing_cols = {str(c).strip(): c for c in df.columns}
  parsed_cols = []
  for clean_name, orig_col in existing_cols.items():
    match = pattern.match(clean_name)
    if match:
      parsed_cols.append((orig_col, match.group(1), int(match.group(2))))

  if not parsed_cols:
    raise ValueError(
        "No 'Actual_YYYY' or 'Budget_YYYY' columns found in DataFrame."
    )

  value_cols = [orig_col for orig_col, _, _ in parsed_cols]

  def _pivot_series(sub_df: pd.DataFrame) -> pd.DataFrame:
    aggregated = sub_df[value_cols].sum(axis=0, min_count=1)
    records = []
    for orig_col, metric_type, year in parsed_cols:
      val = aggregated[orig_col]
      if pd.notna(val):
        records.append({
            "Year": year,
            "Type": metric_type,
            "Value": abs(float(val)) if abs_value else float(val),
        })
    if not records:
      return pd.DataFrame()
    return (
        pd.DataFrame(records)
        .pivot(index="Year", columns="Type", values="Value")
        .sort_index()
    )

  l1_pivoted = _pivot_series(subset)
  if l1_pivoted.empty:
    raise ValueError(
        f"No non-null Actual or Budget values found for InOrOut='{in_or_out}' and"
        f" L1='{L1}'."
    )

  l2_series_list: list[tuple[str, pd.DataFrame]] = []
  if L2_mode != "none" and "L2" in subset.columns:
    l2_clean = subset["L2"].fillna("").astype(str).str.strip()
    valid_l2_names = [
        name for name in l2_clean.unique() if name not in {"", ".", "NoMap", L1}
    ]
    if len(valid_l2_names) > 1:
      for l2_name in valid_l2_names:
        l2_sub = subset[l2_clean == l2_name]
        l2_piv = _pivot_series(l2_sub)
        if not l2_piv.empty:
          l2_series_list.append((l2_name, l2_piv))

  has_l2 = len(l2_series_list) > 0
  mode_label = "Absolute Value" if abs_value else "Actual vs. Budget"

  def _plot_pair(
      target_ax: plt.Axes,
      pivoted: pd.DataFrame,
      actual_label: str,
      budget_label: str,
      color: str | None = None,
      linewidth: float = 2.2,
      markersize: float = 6.0,
      alpha: float = 1.0,
      zorder: int = 3,
  ) -> set[int]:
    years_used = set()
    if "Actual" in pivoted.columns:
      s_act = pivoted["Actual"].dropna()
      if not s_act.empty:
        plot_kwargs = dict(
            marker="o",
            markersize=markersize,
            linewidth=linewidth,
            alpha=alpha,
            label=actual_label,
            zorder=zorder,
        )
        if color is not None:
          plot_kwargs["color"] = color
        target_ax.plot(s_act.index, s_act.values, **plot_kwargs)
        years_used.update(s_act.index.tolist())

    if "Budget" in pivoted.columns:
      s_bud = pivoted["Budget"].dropna()
      if not s_bud.empty:
        plot_kwargs = dict(
            marker="s",
            markersize=markersize,
            linewidth=linewidth,
            linestyle="--",
            alpha=alpha,
            label=budget_label,
            zorder=zorder,
        )
        if color is not None:
          plot_kwargs["color"] = color
        target_ax.plot(s_bud.index, s_bud.values, **plot_kwargs)
        years_used.update(s_bud.index.tolist())

    return years_used

  def _format_axes(
      target_ax: plt.Axes,
      years: list[int],
      title: str,
      show_xlabel: bool = True,
      external_legend: bool = False,
  ):
    if not abs_value:
      target_ax.axhline(0, color="gray", linewidth=0.8, linestyle=":")
    target_ax.set_title(title, fontsize=12, fontweight="bold", pad=10)
    if show_xlabel:
      target_ax.set_xlabel("Year", fontsize=11)
    target_ax.set_ylabel(
        "Absolute Amount ($)" if abs_value else "Amount ($)", fontsize=10
    )
    target_ax.set_xticks(years)
    target_ax.set_xticklabels([str(y) for y in years], rotation=45)
    if xlim is not None:
      target_ax.set_xlim(*xlim)
    target_ax.yaxis.set_major_formatter(mtick.StrMethodFormatter("${x:,.0f}"))
    target_ax.grid(True, linestyle="--", alpha=0.4)
    if external_legend:
      target_ax.legend(
          frameon=True, bbox_to_anchor=(1.02, 1), loc="upper left", fontsize=8.5
      )
    else:
      target_ax.legend(frameon=True)

  # --- MODE 1: Separate subplots ---
  if L2_mode == "separate" and has_l2:
    n_panels = 1 + len(l2_series_list)
    fig, axes = plt.subplots(
        n_panels, 1, figsize=(10, 3.8 * n_panels), sharex=False
    )
    all_years = set()

    l1_act_lbl = f"{L1} Total — Actual" + (" (|value|)" if abs_value else "")
    l1_bud_lbl = f"{L1} Total — Budget" + (" (|value|)" if abs_value else "")
    all_years.update(_plot_pair(axes, l1_pivoted, l1_act_lbl, l1_bud_lbl))

    for idx, (l2_name, l2_piv) in enumerate(l2_series_list, start=1):
      act_lbl = "Actual (|value|)" if abs_value else "Actual"
      bud_lbl = "Budget (|value|)" if abs_value else "Budget"
      all_years.update(_plot_pair(axes[idx], l2_piv, act_lbl, bud_lbl))

    shared_years = sorted(all_years)
    _format_axes(
        axes,
        shared_years,
        f"{L1} Total ({in_or_out}) — {mode_label}",
        show_xlabel=False,
    )
    for idx, (l2_name, _) in enumerate(l2_series_list, start=1):
      _format_axes(
          axes[idx],
          shared_years,
          f"{L1} › {l2_name} ({in_or_out}) — {mode_label}",
          show_xlabel=(idx == n_panels - 1),
      )

    fig.tight_layout()
    if save_path:
      fig.savefig(save_path, dpi=150, bbox_inches="tight")
    return fig, axes

  # --- MODE 2 & 3: Single plot ('combined' or 'none') ---
  created_fig = False
  if ax is None:
    fig, ax = plt.subplots(figsize=(11, 6) if has_l2 else (10, 5.5))
    created_fig = True
  else:
    fig = ax.figure

  plotted_years = set()

  if has_l2:
    l1_act_lbl = f"{L1} Total — Actual" + (" (|value|)" if abs_value else "")
    l1_bud_lbl = f"{L1} Total — Budget" + (" (|value|)" if abs_value else "")
    if "Actual" in l1_pivoted.columns:
      s_act = l1_pivoted["Actual"].dropna()
      if not s_act.empty:
        ax.plot(
            s_act.index,
            s_act.values,
            marker="o",
            markersize=6,
            linewidth=2.8,
            color="black",
            label=l1_act_lbl,
            zorder=5,
        )
        plotted_years.update(s_act.index.tolist())

    if "Budget" in l1_pivoted.columns:
      s_bud = l1_pivoted["Budget"].dropna()
      if not s_bud.empty:
        ax.plot(
            s_bud.index,
            s_bud.values,
            marker="s",
            markersize=6,
            linewidth=2.8,
            linestyle="--",
            color="black",
            label=l1_bud_lbl,
            zorder=5,
        )
        plotted_years.update(s_bud.index.tolist())

    color_cycle = plt.rcParams["axes.prop_cycle"].by_key()["color"]
    for idx, (l2_name, l2_piv) in enumerate(l2_series_list):
      color = color_cycle[idx % len(color_cycle)]
      plotted_years.update(
          _plot_pair(
              ax,
              l2_piv,
              actual_label=f"{l2_name} — Actual",
              budget_label=f"{l2_name} — Budget",
              color=color,
              linewidth=1.5,
              markersize=4.0,
              alpha=0.85,
              zorder=3,
          )
      )
  else:
    plotted_years.update(
        _plot_pair(
            ax,
            l1_pivoted,
            actual_label="Actual (|value|)" if abs_value else "Actual",
            budget_label="Budget (|value|)" if abs_value else "Budget",
        )
    )

  years = sorted(plotted_years)
  _format_axes(
      ax,
      years,
      f"{L1} ({in_or_out}) — {mode_label}",
      show_xlabel=True,
      external_legend=has_l2,
  )

  if created_fig:
    fig.tight_layout()
    if save_path:
      fig.savefig(save_path, dpi=150, bbox_inches="tight")
    return fig, ax

  return ax


###################################################################33
#####################################################################
#####################################################################
# Created using Gemini

import re
from typing import Literal
import matplotlib.pyplot as plt
import matplotlib.ticker as mtick
import pandas as pd


def plot_actual_vs_budget(
    df: pd.DataFrame,
    in_or_out: str,
    L1: str,
    abs_value: bool = False,
    L2_mode: Literal["combined", "separate", "none"] = "combined",
    xlim: tuple[float | int | None, float | int | None] | None = None,
    ax: plt.Axes | None = None,
    save_path: str | None = None,
):
  """Plot Actual and Budget series over time for an L1 grouping and its L2 subcategories."""
  if L2_mode not in {"combined", "separate", "none"}:
    raise ValueError(
        f"Invalid L2_mode='{L2_mode}'. Choose from 'combined', 'separate', or"
        " 'none'."
    )

  if ax is not None and L2_mode == "separate":
    raise ValueError(
        "Cannot use L2_mode='separate' when passing a single external `ax`."
    )

  if xlim is not None and (not isinstance(xlim, tuple) or len(xlim) != 2):
    raise ValueError("`xlim` must be a `(left, right)` tuple or `None`.")

  subset = df[(df["InOrOut"] == in_or_out) & (df["L1"] == L1)].copy()
  if subset.empty:
    available = df[["InOrOut", "L1"]].drop_duplicates().to_dict("records")
    raise ValueError(
        f"No data found for InOrOut='{in_or_out}' and L1='{L1}'. "
        f"Check valid combinations (e.g., {available[:5]}...)."
    )

  pattern = re.compile(r"^(Actual|Budget)_(\d{4})$")
  existing_cols = {str(c).strip(): c for c in df.columns}
  parsed_cols = []
  for clean_name, orig_col in existing_cols.items():
    match = pattern.match(clean_name)
    if match:
      parsed_cols.append((orig_col, match.group(1), int(match.group(2))))

  if not parsed_cols:
    raise ValueError(
        "No 'Actual_YYYY' or 'Budget_YYYY' columns found in DataFrame."
    )

  value_cols = [orig_col for orig_col, _, _ in parsed_cols]

  def _pivot_series(sub_df: pd.DataFrame) -> pd.DataFrame:
    aggregated = sub_df[value_cols].sum(axis=0, min_count=1)
    records = []
    for orig_col, metric_type, year in parsed_cols:
      val = aggregated[orig_col]
      if pd.notna(val):
        records.append({
            "Year": year,
            "Type": metric_type,
            "Value": abs(float(val)) if abs_value else float(val),
        })
    if not records:
      return pd.DataFrame()
    return (
        pd.DataFrame(records)
        .pivot(index="Year", columns="Type", values="Value")
        .sort_index()
    )

  l1_pivoted = _pivot_series(subset)
  if l1_pivoted.empty:
    raise ValueError(
        f"No non-null Actual or Budget values found for InOrOut='{in_or_out}' and"
        f" L1='{L1}'."
    )

  l2_series_list: list[tuple[str, pd.DataFrame]] = []
  if L2_mode != "none" and "L2" in subset.columns:
    l2_clean = subset["L2"].fillna("").astype(str).str.strip()
    valid_l2_names = [
        name for name in l2_clean.unique() if name not in {"", ".", "NoMap", L1}
    ]
    if len(valid_l2_names) > 1:
      for l2_name in valid_l2_names:
        l2_sub = subset[l2_clean == l2_name]
        l2_piv = _pivot_series(l2_sub)
        if not l2_piv.empty:
          l2_series_list.append((l2_name, l2_piv))

  has_l2 = len(l2_series_list) > 0
  mode_label = "Absolute Value" if abs_value else "Actual vs. Budget"

  def _plot_pair(
      target_ax: plt.Axes,
      pivoted: pd.DataFrame,
      actual_label: str,
      budget_label: str,
      color: str | None = None,
      linewidth: float = 2.2,
      markersize: float = 6.0,
      alpha: float = 1.0,
      zorder: int = 3,
  ) -> set[int]:
    years_used = set()
    if "Actual" in pivoted.columns:
      s_act = pivoted["Actual"].dropna()
      if not s_act.empty:
        plot_kwargs = dict(
            marker="o",
            markersize=markersize,
            linewidth=linewidth,
            alpha=alpha,
            label=actual_label,
            zorder=zorder,
        )
        if color is not None:
          plot_kwargs["color"] = color
        target_ax.plot(s_act.index, s_act.values, **plot_kwargs)
        years_used.update(s_act.index.tolist())

    if "Budget" in pivoted.columns:
      s_bud = pivoted["Budget"].dropna()
      if not s_bud.empty:
        plot_kwargs = dict(
            marker="s",
            markersize=markersize,
            linewidth=linewidth,
            linestyle="--",
            alpha=alpha,
            label=budget_label,
            zorder=zorder,
        )
        if color is not None:
          plot_kwargs["color"] = color
        target_ax.plot(s_bud.index, s_bud.values, **plot_kwargs)
        years_used.update(s_bud.index.tolist())

    return years_used

  def _format_axes(
      target_ax: plt.Axes,
      years: list[int],
      title: str,
      show_xlabel: bool = True,
      external_legend: bool = False,
  ):
    if not abs_value:
      target_ax.axhline(0, color="gray", linewidth=0.8, linestyle=":")
    target_ax.set_title(title, fontsize=12, fontweight="bold", pad=10)
    if show_xlabel:
      target_ax.set_xlabel("Year", fontsize=11)
    target_ax.set_ylabel(
        "Absolute Amount ($)" if abs_value else "Amount ($)", fontsize=10
    )
    target_ax.set_xticks(years)
    target_ax.set_xticklabels([str(y) for y in years], rotation=45)
    if xlim is not None:
      target_ax.set_xlim(*xlim)
    target_ax.yaxis.set_major_formatter(mtick.StrMethodFormatter("${x:,.0f}"))
    target_ax.grid(True, linestyle="--", alpha=0.4)
    if external_legend:
      target_ax.legend(
          frameon=True, bbox_to_anchor=(1.02, 1), loc="upper left", fontsize=8.5
      )
    else:
      target_ax.legend(frameon=True)

  # --- MODE 1: Separate subplots ---
  if L2_mode == "separate" and has_l2:
    n_panels = 1 + len(l2_series_list)
    fig, axes = plt.subplots(
        n_panels, 1, figsize=(10, 3.8 * n_panels), sharex=False
    )
    all_years = set()

    l1_act_lbl = f"{L1} Total — Actual" + (" (|value|)" if abs_value else "")
    l1_bud_lbl = f"{L1} Total — Budget" + (" (|value|)" if abs_value else "")
    all_years.update(_plot_pair(axes[0], l1_pivoted, l1_act_lbl, l1_bud_lbl))

    for idx, (l2_name, l2_piv) in enumerate(l2_series_list, start=1):
      act_lbl = "Actual (|value|)" if abs_value else "Actual"
      bud_lbl = "Budget (|value|)" if abs_value else "Budget"
      all_years.update(_plot_pair(axes[idx], l2_piv, act_lbl, bud_lbl))

    shared_years = sorted(all_years)
    _format_axes(
        axes[0],
        shared_years,
        f"{L1} Total ({in_or_out}) — {mode_label}",
        show_xlabel=False,
    )
    for idx, (l2_name, _) in enumerate(l2_series_list, start=1):
      _format_axes(
          axes[idx],
          shared_years,
          f"{L1} › {l2_name} ({in_or_out}) — {mode_label}",
          show_xlabel=(idx == n_panels - 1),
      )

    fig.tight_layout()
    if save_path:
      fig.savefig(save_path, dpi=150, bbox_inches="tight")
    return fig, axes

  # --- MODE 2 & 3: Single plot ('combined' or 'none') ---
  created_fig = False
  if ax is None:
    fig, ax = plt.subplots(figsize=(11, 6) if has_l2 else (10, 5.5))
    created_fig = True
  else:
    fig = ax.figure

  plotted_years = set()

  if has_l2:
    l1_act_lbl = f"{L1} Total — Actual" + (" (|value|)" if abs_value else "")
    l1_bud_lbl = f"{L1} Total — Budget" + (" (|value|)" if abs_value else "")
    if "Actual" in l1_pivoted.columns:
      s_act = l1_pivoted["Actual"].dropna()
      if not s_act.empty:
        ax.plot(
            s_act.index,
            s_act.values,
            marker="o",
            markersize=6,
            linewidth=2.8,
            color="black",
            label=l1_act_lbl,
            zorder=5,
        )
        plotted_years.update(s_act.index.tolist())

    if "Budget" in l1_pivoted.columns:
      s_bud = l1_pivoted["Budget"].dropna()
      if not s_bud.empty:
        ax.plot(
            s_bud.index,
            s_bud.values,
            marker="s",
            markersize=6,
            linewidth=2.8,
            linestyle="--",
            color="black",
            label=l1_bud_lbl,
            zorder=5,
        )
        plotted_years.update(s_bud.index.tolist())

    color_cycle = plt.rcParams["axes.prop_cycle"].by_key()["color"]
    for idx, (l2_name, l2_piv) in enumerate(l2_series_list):
      color = color_cycle[idx % len(color_cycle)]
      plotted_years.update(
          _plot_pair(
              ax,
              l2_piv,
              actual_label=f"{l2_name} — Actual",
              budget_label=f"{l2_name} — Budget",
              color=color,
              linewidth=1.5,
              markersize=4.0,
              alpha=0.85,
              zorder=3,
          )
      )
  else:
    plotted_years.update(
        _plot_pair(
            ax,
            l1_pivoted,
            actual_label="Actual (|value|)" if abs_value else "Actual",
            budget_label="Budget (|value|)" if abs_value else "Budget",
        )
    )

  years = sorted(plotted_years)
  _format_axes(
      ax,
      years,
      f"{L1} ({in_or_out}) — {mode_label}",
      show_xlabel=True,
      external_legend=has_l2,
  )

  if created_fig:
    fig.tight_layout()
    if save_path:
      fig.savefig(save_path, dpi=150, bbox_inches="tight")
    return fig, ax

  return ax

def get_year_range(df: pd.DataFrame) -> tuple[int, int]:
  """Return (min_year, max_year) across all Actual_YYYY and Budget_YYYY columns."""
  pattern = re.compile(r"^(?:Actual|Budget)_(\d{4})$")
  years = [
      int(match.group(1))
      for col in df.columns
      if (match := pattern.match(str(col).strip()))
  ]
  if not years:
    raise ValueError(
        "No 'Actual_YYYY' or 'Budget_YYYY' columns found in DataFrame."
    )
  return min(years), max(years)