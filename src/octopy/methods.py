import numpy as np
from scipy.stats import chi2

from .fitting import Errors, PlotErrors, PolynomialFit, polynomial_fit

__all__ = ["Errors", "PlotErrors", "PolynomialFit", "polynomial_fit"]


def k_means(X, k, max_iters=100):
    """Perform k-means clustering on the dataset X."""
    n_samples, n_features = X.shape
    # Initialize centroids randomly from the data points
    rng = np.random.default_rng()
    centroids = X[rng.choice(n_samples, k, replace=False)]
    for _ in range(max_iters):
        # Assign each sample to the nearest centroid
        distances = np.linalg.norm(X[:, np.newaxis, :] - centroids[np.newaxis, :, :], axis=2)
        labels = np.argmin(distances, axis=1)
        # Update centroids
        new_centroids = np.array([X[labels == i].mean(axis=0) for i in range(k)])
        if np.allclose(centroids, new_centroids):
            break
        centroids = new_centroids
    return centroids, labels


def chi_squared(y_obs, y_exp, y_err):
    """Compute the chi-squared statistic for observed and expected data with errors."""
    y_obs = np.asarray(y_obs)
    y_exp = np.asarray(y_exp)
    y_err = np.asarray(y_err)
    chi2 = np.sum(((y_obs - y_exp) / y_err) ** 2)
    return chi2


def reduced_chi_squared(y_obs, y_exp, y_err, dof):
    """Compute the reduced chi-squared statistic for observed and expected data with errors."""
    chi2 = chi_squared(y_obs, y_exp, y_err)
    return chi2 / dof


def p_value_chi_squared(y_obs, y_exp, y_err, dof=1):
    """Compute the p-value for the chi-squared statistic with the given degrees of freedom."""
    chi2_stat = chi_squared(y_obs, y_exp, y_err)
    p_value = 1 - chi2.cdf(chi2_stat, dof)
    return p_value
