from pathlib import Path
from typing import Optional, Union

import seaborn as sns
from matplotlib import font_manager
from matplotlib import pyplot as plt
from matplotlib.axes import Axes
from matplotlib.cm import ScalarMappable
from matplotlib.colorbar import Colorbar
from matplotlib.colors import Colormap
from matplotlib.figure import Figure

PathLike = Union[str, Path]

_FONT_DIR = Path(__file__).parent / "fonts"  # bundled Noto Sans (SIL OFL 1.1)

DEFAULT_CMAP = "crest"  # sequential; "flare" is the other recommended sequential map
DIVERGING_CMAP = "Spectral"  # for data centred on a meaningful midpoint


def get_cmap(cmap: Optional[Union[str, Colormap]] = None) -> Colormap:
    """Resolve a Seaborn/Matplotlib colormap name or object; ``None`` gives ``DEFAULT_CMAP``."""
    if isinstance(cmap, Colormap):
        return cmap
    return sns.color_palette(DEFAULT_CMAP if cmap is None else cmap, as_cmap=True)


def add_colorbar(
    fig: Figure, ax: Axes, mappable: ScalarMappable, label: Optional[str] = None
) -> Colorbar:
    """Attach a colourbar for ``mappable`` to ``ax``, optionally labelled."""
    cbar = fig.colorbar(mappable, ax=ax)
    if label is not None:
        cbar.set_label(label)
    return cbar


def apply_theme(font_family: str = "Noto Sans") -> None:
    """Apply the library's Seaborn theme globally with the selected font family."""
    for font_file in _FONT_DIR.glob("*.ttf"):
        font_manager.fontManager.addfont(str(font_file))
    installed = {f.name for f in font_manager.fontManager.ttflist}
    families = [font_family] if font_family in installed else []
    families.append("DejaVu Sans")
    sns.set_theme(
        style="darkgrid",
        rc={"axes.facecolor": ".9", "font.family": families},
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
        ax.set_title(title, fontdict={"fontsize": 14, "fontweight": "bold"})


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