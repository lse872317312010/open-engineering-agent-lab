"""Source-pinned Spot contact-nullspace audit; not full inertial identification."""

import argparse
import hashlib
import io
import json
import math
import tempfile
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path

import numpy as np

BASE = "6d7d52852414f43f6e1a20a09b02f2cdbc0c13c3"
DOI = "10.1109/ICRA55743.2025.11128710"
AUTHOR = "016dcd15b9bda8af5fb5660debde98cb9393bf53"
AAM_SHA = "e0ad20a029efb51d1f628619adeafeb7e2d4c98b0231c86daa3f43e8d08c26d1"
PINS = {
    "data/spot_robot_contact.dat": (
        1050000, "165e577fb9ab2a2b85db2a01d8bfd4b3ccf5dc9ff779fd79f657fb6c1324c459",
        "05792961eec9de45cf9e3559d8c94eb056ad5cb0",
    ),
    "data/spot_robot_ddq.dat": (
        4820049, "1eca22ee7cbe1821ab2136eb27eddaefae61f102af991dd6cefe348e017aace3",
        "7579e3296f8b6b0414040077a0251dbdd89028db",
    ),
    "data/spot_robot_dq.dat": (
        4820586, "addc6c1d48417a17fc09b4366a326a2edb34798bfcba9dfd915cdc6f49cf4e74",
        "959e75168d158469d8197e91a94b4abfe2a3f0f9",
    ),
    "data/spot_robot_q.dat": (
        5083423, "172281d333e2f916fe21b8dad36dc690e8002377c0130f1730a162ed3e137811",
        "3d446952e1e5d22bb4bf3c0edd8eca9a11caf1dc",
    ),
    "data/spot_robot_tau.dat": (
        3184830, "85ef7b4baca10ea1c5664319e4d3622ec75308794e717abca5112355df4f79f3",
        "875b1ba61021773f02f62b147a6c7b058585d72f",
    ),
    "files/spot_description/spot.urdf": (
        18336, "535ee45ec8e0038fdc79b7d3e85cb1b3139d427a38387efc82f8bbb2c8c432ef",
        "1e7f2ad40489211165fb5169ca62f9e4a412f702",
    ),
    "files/spot_description/spot_config.yaml": (
        488, "bc897d677d4c10d352c62e006d6660c0000cd32bc9e0f18c88977db6d63d0823",
        "4a14b98b87cdf89be16fc6e2f6d800ca1b287c0d",
    ),
    "LICENSE": (
        1527, "5808c88c0b74ee4c06fbe66236cd4eea5cf1e4cb263f2bfe057ac0084417e8d8",
        "67da3196e2707cb0d74406a703ffa2ffb07139ac",
    ),
    "README.md": (
        6133, "6c58d3540335c7f38481cec7f98b2d3f1d4864ca5abd9f38618d76146986d9f0",
        "2abed124b5d24912837c03425a69a088d1e53e83",
    ),
    "demo/run_identification.py": (
        9192, "bf686bdcc24fa561c6df5bb2f1d1004608f1f6298c9ccb51a8ad3148c741ae73",
        "08276e43ea38a6529e8f27fd28abcefcad1208bb",
    ),
    "src/dynamics/quadrupd_dynamics.py": (
        2417, "b96780ef249c9bce975e99611c9ab284b3022dc2fa2f9584df7597f168652732",
        "01996fd1995257180e08d021799c1d1789ee1937",
    ),
    "src/dynamics/rigid_body_dynamics.py": (
        35246, "0317ba5fcf4f433aec4ba1b83d34bca2a20d3809584dbb0f92cdaaf52707d12d",
        "cf6102cda0454f2597351b28b0eac9e40fb53848",
    ),
}
LEGS = ("front_left", "front_right", "rear_left", "rear_right")
FEET = ("fl_foot", "fr_foot", "rl_foot", "rr_foot")
N = 10500
STRIDE = 10
FD_STEP = 1e-6
RCOND = 1e-10


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def read_pin(path, size, sha256, blob=None):
    if not path.is_file() or path.is_symlink():
        raise ValueError("Expected regular authorized local source")
    with path.open("rb") as f:
        raw = f.read(size+1)
    if len(raw) != size or sha(raw) != sha256:
        raise ValueError("Source SHA256/length mismatch")
    if blob is not None:
        git_blob = hashlib.sha1(f"blob {len(raw)}\0".encode()+raw).hexdigest()
        if git_blob != blob:
            raise ValueError("Source Git blob mismatch")
    return raw


def read_array(raw, shape):
    data = np.loadtxt(io.BytesIO(raw), delimiter="\t", dtype=float)
    if data.shape != shape or not np.isfinite(data).all():
        raise ValueError("Source data shape/nonfinite")
    return data.T


def vec(node, key):
    v = np.asarray([float(x) for x in node.attrib[key].split()])
    if v.shape != (3,) or not np.isfinite(v).all():
        raise ValueError("Invalid URDF vector")
    return v


def parse_legs(raw, config):
    # Parse only known geometry, not meshes or plugins. All joint RPY is zero.
    tree = ET.fromstring(raw)
    joints = {j.attrib["name"]: j for j in tree.findall("joint")}
    text = config.decode()
    indices = [text.index(f'"{f}"') for f in FEET]
    if indices != sorted(indices):
        raise ValueError("Contact frame order differs")
    chains = []
    for leg, foot in zip(LEGS, FEET, strict=True):
        names = [leg+"_hip_x", leg+"_hip_y", leg+"_knee", foot[:2]+"_ankle"]
        expected_children = [leg+"_hip", leg+"_upper_leg", leg+"_lower_leg", foot]
        parent = "body"
        chain = []
        for i, (name, child) in enumerate(zip(names, expected_children, strict=True)):
            j = joints[name]
            if j.find("parent").attrib["link"] != parent or j.find("child").attrib["link"] != child:
                raise ValueError("Unexpected URDF chain")
            origin = j.find("origin")
            if not np.all(vec(origin, "rpy") == 0):
                raise ValueError("Unsupported nonzero URDF origin RPY")
            axis = None if i == 3 else vec(j.find("axis"), "xyz")
            expected_axis = np.asarray([1,0,0] if i == 0 else [0,1,0])
            if axis is not None and not np.array_equal(axis, expected_axis):
                raise ValueError("Unexpected joint axis")
            if j.attrib["type"] != ("fixed" if i == 3 else "revolute"):
                raise ValueError("Unexpected joint type")
            chain.append((vec(origin, "xyz"), axis))
            parent = child
        chains.append(chain)
    return chains


def skew(v):
    x,y,z = v
    return np.array([[0,-z,y],[z,0,-x],[-y,x,0]], float)


def rotation(axis, angle):
    k = skew(axis)
    return np.eye(3) + math.sin(angle)*k + (1-math.cos(angle))*(k@k)


def quat_rotation(q):
    n = np.linalg.norm(q)
    if not math.isfinite(n) or abs(n-1) > .001:
        raise ValueError("Free-flyer quaternion norm outside tolerance")
    x,y,z,w = q/n
    return np.array([
        [1-2*(y*y+z*z), 2*(x*y-z*w), 2*(x*z+y*w)],
        [2*(x*y+z*w), 1-2*(x*x+z*z), 2*(y*z-x*w)],
        [2*(x*z-y*w), 2*(y*z+x*w), 1-2*(x*x+y*y)],
    ])


def leg_analytic(chain, angles):
    r, p = np.eye(3), np.zeros(3)
    axes, centers = [], []
    for i, (xyz, axis) in enumerate(chain):
        p = p + r@xyz
        if axis is not None:
            centers.append(p.copy())
            axes.append(r@axis)
            r = r@rotation(axis, float(angles[i]))
    j = np.column_stack([np.cross(a,p-c) for a,c in zip(axes,centers,strict=True)])
    return p,j


def leg_forward_independent(chain, angles):
    # Independent homogeneous fixed-axis implementation; no geometric cross products.
    t = np.eye(4)
    for i,(xyz,axis) in enumerate(chain):
        h = np.eye(4)
        h[:3,3] = xyz
        if axis is not None:
            co,si = math.cos(angles[i]),math.sin(angles[i])
            h[:3,:3] = (
                [[1,0,0],[0,co,-si],[0,si,co]] if i == 0
                else [[co,0,si],[0,1,0],[-si,0,co]]
            )
        t = t@h
    return t[:3,3]


def analytic_contact_jacobian(chains, q, active):
    if q.shape != (19,) or not np.isfinite(q).all():
        raise ValueError("Invalid generalized configuration")
    r = quat_rotation(q[3:7])
    rows = []
    for k in active:
        p,joint = leg_analytic(chains[k], q[7+3*k:10+3*k])
        j = np.zeros((3,18))
        # Pinocchio free-flyer velocity in local/body coordinates, linear then angular.
        j[:,:3] = r
        j[:,3:6] = -r@skew(p)
        j[:,6+3*k:9+3*k] = r@joint
        rows.append(j)
    if not rows:
        raise ValueError("No active contact; contact projection unobservable")
    return np.vstack(rows)


def independent_axis_rot(index,angle):
    c,s = math.cos(angle),math.sin(angle)
    if index == 0:
        return np.array([[1,0,0],[0,c,-s],[0,s,c]])
    if index == 1:
        return np.array([[c,0,s],[0,1,0],[-s,0,c]])
    return np.array([[c,-s,0],[s,c,0],[0,0,1]])


def fd_contact_jacobian(chains,q,active):
    r0 = quat_rotation(q[3:7])
    # Independent central finite differences in 18-dimensional local tangent,
    # with the same quaternion-to-rotation convention.
    j = np.empty((3*len(active),18))
    for col in range(18):
        points = []
        for sign in (-1,1):
            eps = sign*FD_STEP
            t,r = q[:3].copy(),r0
            angles = q[7:].copy()
            if col < 3:
                t = t + eps*r[:,col]
            elif col < 6:
                r = r@independent_axis_rot(col-3,eps)
            else:
                angles[col-6] += eps
            points.append(np.concatenate([
                t+r@leg_forward_independent(chains[k],angles[3*k:3*k+3]) for k in active
            ]))
        j[:,col] = (points[1]-points[0])/(2*FD_STEP)
    return j


def projector(j):
    if j.ndim != 2 or j.shape[1] != 18 or j.shape[0] < 1 or not np.isfinite(j).all():
        raise ValueError("Undefined contact Jacobian")
    sv = np.linalg.svd(j,compute_uv=False)
    rank = int(np.sum(sv > RCOND*sv[0]))
    if rank != j.shape[0]:
        raise ValueError("Rank-deficient contact Jacobian; rejected")
    p = np.eye(18)-np.linalg.pinv(j,rcond=RCOND)@j
    q,_ = np.linalg.qr(j.T,mode="reduced")
    independent = np.eye(18)-q@q.T
    return p,independent,rank,float(sv[-1]),float(sv[0]/sv[-1])


def error(a):
    return float(np.max(np.abs(a), initial=0))


def audit(chains,q,v,tau,contact):
    rows = Counter()
    ranks = Counter()
    rejected = Counter()
    maxima = {
        k: 0.0 for k in ("jacobian_analytic_fd", "svd_vs_qr_projector", "idempotence",
                          "symmetry", "J_P", "synthetic_contact_force_annihilation",
                          "projected_torque_svd_qr")
    }
    contacts = []
    projected = []
    orig = []
    min_sv = math.inf
    max_cond = 0.0
    for i in range(0,len(q),STRIDE):
        active = np.flatnonzero(contact[i] == 1).tolist()
        rows[str(len(active))] += 1
        if not active:
            rejected["no_active_contact"] += 1
            continue
        j = analytic_contact_jacobian(chains,q[i],active)
        try:
            p,independent,rank,smin,cond = projector(j)
        except ValueError:
            rejected["rank_deficient_contact"] += 1
            continue
        fd = fd_contact_jacobian(chains,q[i],active)
        # Synthetic contact-vector algebra check, explicitly not measured force.
        contact_vector = np.arange(1,j.shape[0]+1,dtype=float)
        st = np.r_[np.zeros(6),tau[i]]
        a,b = p@st,independent@st
        actuator_map = p[:,6:]
        map_rank = int(np.linalg.matrix_rank(actuator_map,tol=1e-9))
        ranks[f"contact_rank_{rank}_projected_actuation_rank_{map_rank}"] += 1
        for name,value in {
            "jacobian_analytic_fd": error(j-fd),
            "svd_vs_qr_projector": error(p-independent),
            "idempotence": error(p@p-p),
            "symmetry": error(p-p.T),
            "J_P": error(j@p),
            "synthetic_contact_force_annihilation": error(p@j.T@contact_vector),
            "projected_torque_svd_qr": error(a-b),
        }.items():
            maxima[name] = max(maxima[name],value)
        min_sv = min(min_sv,smin)
        max_cond = max(max_cond,cond)
        contacts.append(np.linalg.norm(j@v[i])/math.sqrt(len(active)))
        projected.append(np.linalg.norm(a))
        orig.append(np.linalg.norm(st))
    if not orig:
        raise ValueError("No accepted configurations")
    if maxima["jacobian_analytic_fd"] > 1e-8 or any(
        v > 1e-9 for k,v in maxima.items() if k != "jacobian_analytic_fd"
    ):
        raise ValueError("Independent projection/Jacobian tolerance exceeded")
    return {
        "attempted": len(range(0,len(q),STRIDE)), "accepted": len(orig),
        "rejected": dict(rejected), "active_contact_counts": dict(rows),
        "rank_histogram": dict(ranks), "minimum_contact_singular_value": min_sv,
        "maximum_contact_condition_number": max_cond,
        "max_absolute_residual": maxima,
        "reported_contact_speed_per_foot_rms_m_s": float(np.sqrt(np.mean(np.square(contacts)))),
        "reported_contact_speed_per_foot_max_m_s": max(contacts),
        "original_generalized_torque_norm_rms_mixed_units": (
            float(np.sqrt(np.mean(np.square(orig))))
        ),
        "projected_generalized_torque_norm_rms_mixed_units": (
            float(np.sqrt(np.mean(np.square(projected))))
        ),
        "projection_is_not_physical_contact_force_estimation": True,
        "complete_actuation_inverse_or_inertial_identification_asserted": False,
    }


def render(root):
    pdf = read_pin(root/"paper.pdf",2596806,AAM_SHA)
    if not pdf.startswith(b"%PDF-"):
        raise ValueError("Expected author manuscript PDF")
    sources = {path:read_pin(root/"author"/path,*pin) for path,pin in PINS.items()}
    arrays = {key:read_array(sources["data/spot_robot_"+key+".dat"],(dim,N))
              for key,dim in (("q",19),("dq",18),("ddq",18),("tau",12),("contact",4))}
    q,v,tau,contact = (arrays[key] for key in ("q","dq","tau","contact"))
    if not np.all((contact == 0)|(contact == 1)):
        raise ValueError("Non-binary contact schedule")
    chains = parse_legs(sources["files/spot_description/spot.urdf"],
                        sources["files/spot_description/spot_config.yaml"])
    # Paper describes 100 Hz publishing; arrays contain no timestamps.
    derivative = np.diff(q[:,7:],axis=0)/.01
    vel_rms = np.sqrt(np.mean((derivative-v[:-1,6:])**2,axis=0))
    norms = np.linalg.norm(q[:,3:7],axis=1)
    return {
        "schema": "oeal.khorshidi-spot-contact-audit/1", "reference_oeal_commit": BASE,
        "paper_doi": DOI, "paper_edition": "author arXiv 2409.09850v2 dated 2025-03-18; not VOR",
        "paper_sha256": AAM_SHA,
        "author_repo": "https://github.com/ShahramKhorshidi/legged_robot_system_identification",
        "author_commit": AUTHOR, "repository_license": "BSD-3-Clause, University of Bonn 2025",
        "source_pins": {k:dict(bytes=n,sha256=s,git_blob=g) for k,(n,s,g) in PINS.items()},
        "raw_samples": N, "sampling_rate_stated_hz": 100,
        "timestamps_in_arrays": False, "coordinate_convention": (
            "q translation, xyzw free-flyer quaternion, FL FR RL RR three joints each; "
            "local base tangent linear then angular as in Pinocchio. "
            "Author code uses J6[0:3] for point contacts despite conflicting docstring."
        ),
        "contact_counts_full": {str(int(k)):int(v) for k,v in
                                Counter(np.sum(contact,axis=1)).items()},
        "quaternion_norm_min_max": [float(norms.min()),float(norms.max())],
        "raw_nominal_dt_finite_difference_vs_reported_dq_rms_rad_s": vel_rms.tolist(),
        "audit": audit(chains,q,v,tau,contact),
        "source_torque_semantics": (
            "Author robot joint torque telemetry (measured/estimated interface); "
            "not an independent calibrated shaft or foot force measurement."
        ),
        "scope": (
            "Independent point-contact kinematics and Eq2a/Eq6 projection on measured data; "
            "no actual contact force, friction/inertia fit, LMI/NLS, dynamic plant or torque loop."
        ),
        "raw_data_exported": False, "author_code_executed": False,
        "full_scientific_acceptance": False, "independent_hardware_verified": False,
        "native_closed_loop_verified": False,
    }


def json_bytes(x):
    return (json.dumps(x,indent=2,sort_keys=True,allow_nan=False)+"\n").encode()


def run(root,out,*,verify_only=False):
    target = Path(out)
    if verify_only:
        if not target.is_dir() or target.is_symlink():
            raise ValueError("Missing or linked output")
    elif target.exists() or target.is_symlink():
        raise ValueError("Output exists")
    result = json_bytes(render(Path(root)))
    receipt = json_bytes({
        "schema":"oeal.khorshidi-contact-receipt/1", "paper_doi":DOI,
        "reference_oeal_commit":BASE,
        "artifacts":{"result.json":{"bytes":len(result),"sha256":sha(result)}},
    })
    files = {"result.json":result,"receipt.json":receipt}
    if verify_only:
        if set(files) != {p.name for p in target.iterdir()}:
            raise ValueError("Unexpected receipt inventory")
        for name,data in files.items():
            p = target/name
            if not p.is_file() or p.is_symlink() or p.read_bytes() != data:
                raise ValueError("Receipt replay mismatch")
    else:
        with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
            stage = Path(tmp)/"result"
            stage.mkdir()
            for name,data in files.items():
                (stage/name).write_bytes(data)
            if target.exists() or target.is_symlink():
                raise ValueError("Output exists")
            stage.rename(target)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root",required=True,type=Path)
    parser.add_argument("--out",required=True,type=Path)
    parser.add_argument("--verify-only",action="store_true")
    a=parser.parse_args()
    try:
        run(a.source_root,a.out,verify_only=a.verify_only)
    except (OSError,ValueError,RuntimeError) as exc:
        parser.exit(1,f"{exc}\n")


if __name__=="__main__":
    main()
