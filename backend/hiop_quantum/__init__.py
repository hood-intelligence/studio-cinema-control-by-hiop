"""HIOP IBM Quantum Integration Profile QP0. Additive profile. Not a new product. Not IBM-certified."""

PRODUCTION_CERTIFIED = False
PROFILE = "ibm-quantum-qp0"
API_VERSION = "v1"

from .profile import authorize_quantum_effect as authorize_quantum_effect
