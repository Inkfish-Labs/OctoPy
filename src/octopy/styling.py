from pathlib import Path
from typing import Any, Mapping, Optional, Sequence, Union

import matplotlib as mpl
import seaborn as sns
from matplotlib import font_manager
from matplotlib import pyplot as plt
from matplotlib.axes import Axes
from matplotlib.cm import ScalarMappable
from matplotlib.colorbar import Colorbar
from matplotlib.colors import Colormap
from matplotlib.figure import Figure

PathLike = Union[str, Path]
CmapLike = Union[str, Colormap]
PaletteLike = Union[str, Sequence[Any]]

_FONT_DIR = Path(__file__).parent / "fonts"  # bundled Noto Sans (SIL OFL 1.1)

DEFAULT_CMAP = "crest"  # sequential; "flare" is the other recommended sequential map
DIVERGING_CMAP = "Spectral"  # for data centred on a meaningful midpoint

_THEMES = {
    "notebook": {
        "axes.facecolor": ".94",
        "axes.titlesize": 14,
        "axes.labelsize": 12,
        "xtick.labelsize": 10,
        "ytick.labelsize": 10,
        "lines.linewidth": 2,
    },
    "paper": {
        "axes.facecolor": "white",
        "axes.edgecolor": ".25",
        "axes.titlesize": 12,
        "axes.labelsize": 10,
        "xtick.labelsize": 9,
        "ytick.labelsize": 9,
        "lines.linewidth": 1.5,
        "grid.color": ".85",
    },
    "presentation": {
        "axes.facecolor": ".96",
        "axes.titlesize": 20,
        "axes.labelsize": 16,
        "xtick.labelsize": 14,
        "ytick.labelsize": 14,
        "lines.linewidth": 3,
    },
}


def get_cmap(cmap: Optional[CmapLike] = None) -> Colormap:
    """Resolve a colormap, using Matplotlib's current global colormap by default."""
    if isinstance(cmap, Colormap):
        return cmap
    name = plt.rcParams["image.cmap"] if cmap is None else cmap
    try:
        return mpl.colormaps.get_cmap(name)
    except ValueError:
        return sns.color_palette(name, as_cmap=True)


def _set_global_cmap(cmap: Optional[CmapLike]) -> Colormap:
    resolved = get_cmap(DEFAULT_CMAP if cmap is None else cmap)
    try:
        mpl.colormaps.get_cmap(resolved.name)
    except ValueError:
        try:
            mpl.colormaps.register(resolved)
        except ValueError as exc:
            raise ValueError(f"could not register colormap {resolved.name!r}") from exc
    plt.rcParams["image.cmap"] = resolved.name
    return resolved


def add_colorbar(
    fig: Figure, ax: Axes, mappable: ScalarMappable, label: Optional[str] = None
) -> Colorbar:
    """Attach a colourbar for ``mappable`` to ``ax``, optionally labelled."""
    cbar = fig.colorbar(mappable, ax=ax)
    if label is not None:
        cbar.set_label(label)
    return cbar


def apply_theme(
    font_family: str = "Noto Sans",
    *,
    preset: str = "notebook",
    cmap: Optional[CmapLike] = DEFAULT_CMAP,
    palette: Optional[PaletteLike] = None,
    rc: Optional[Mapping[str, Any]] = None,
) -> None:
    """
    Apply a global Seaborn/Matplotlib theme.

    ``cmap`` controls Matplotlib's default image colormap, ``palette`` controls
    the axes colour cycle, and ``rc`` supplies additional Matplotlib settings.
    Values in ``rc`` take precedence over the preset.
    """
    if preset not in _THEMES:
        raise ValueError(f"preset must be one of: {', '.join(_THEMES)}")
    for font_file in _FONT_DIR.glob("*.ttf"):
        font_manager.fontManager.addfont(str(font_file))
    installed = {f.name for f in font_manager.fontManager.ttflist}
    families = [font_family] if font_family in installed else ["DejaVu Sans"]
    theme_rc = {**_THEMES[preset], "font.family": families}
    if rc is not None:
        theme_rc.update(rc)
    rc_cmap = theme_rc.pop("image.cmap", cmap)
    resolved_cmap = _set_global_cmap(rc_cmap)
    sns.set_theme(
        style="whitegrid" if preset == "paper" else "darkgrid",
        palette=palette,
        rc={**theme_rc, "image.cmap": resolved_cmap.name},
    )


def style_axis(
    ax: Axes,
    title: Optional[str] = None,
    xlabel: Optional[str] = None,
    ylabel: Optional[str] = None,
) -> None:
    """Set a bold title and axis labels on ``ax``."""
    if xlabel is not None:
        ax.set_xlabel(xlabel)
    if ylabel is not None:
        ax.set_ylabel(ylabel)
    if title is not None:
        ax.set_title(title, fontweight="bold")


def quick_style(
    ax: Axes,
    *,
    preset: str = "paper",
    cmap: Optional[CmapLike] = DEFAULT_CMAP,
    palette: Optional[PaletteLike] = None,
    rc: Optional[Mapping[str, Any]] = None,
    title: Optional[str] = None,
    xlabel: Optional[str] = None,
    ylabel: Optional[str] = None,
    legend: bool = True,
) -> Axes:
    """Apply a common theme and axis styling in one call."""
    apply_theme(preset=preset, cmap=cmap, palette=palette, rc=rc)
    style_axis(ax, title, xlabel, ylabel)
    if legend and ax.get_legend_handles_labels()[0]:
        ax.legend()
    return ax


def show_plot(fig: Optional[Figure] = None) -> Figure:
    """Display a figure, or the current figure when none is supplied."""
    figure = fig if fig is not None else plt.gcf()
    plt.show()
    return figure


def finish_plot(
    fig: Figure,
    filename: Optional[PathLike] = None,
    save_directory: Optional[PathLike] = None,
    show: bool = False,
    *,
    dpi: Optional[float] = None,
) -> Figure:
    """
    Tidy the layout, optionally save the figure, optionally show it,
    and return it. The save directory is created if it does not exist.
    """
    fig.tight_layout()
    if filename is not None:
        directory = Path(save_directory) if save_directory is not None else Path.cwd()
        directory.mkdir(parents=True, exist_ok=True)
        path = directory / filename
        path.parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(path, dpi=dpi)
    if show:
        plt.show()
    return fig