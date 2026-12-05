"""Public Kubernetes backend assembled from focused operations."""

from graybench_runner.backend_admin import BackendAdmin
from graybench_runner.backend_base import BackendBase, BackendError
from graybench_runner.backend_jobs import BackendJobs
from graybench_runner.backend_resources import BackendResources

__all__ = ["BackendError", "KubernetesBackend"]


class KubernetesBackend(BackendJobs, BackendAdmin, BackendResources, BackendBase):
    """Coordinate cluster resources, faultd, and loadgen operations."""
