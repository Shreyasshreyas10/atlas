"""Department-specific future research roadmaps and strategic frontier recommendations."""

from __future__ import annotations

from typing import Any
from app.config import get_settings
from app.services.llm import complete_json

DEPARTMENT_KNOWLEDGE_BASE: dict[str, dict[str, Any]] = {
    "computer": {
        "domain": "Computer Science & Engineering",
        "frontiers": [
            {
                "title": "Quantized TinyML & Neuromorphic Inference on Resource-Constrained Edge Microcontrollers",
                "problem_statement": "Deploying sub-100KB quantized neural network models on ARM Cortex-M/RISC-V edge silicon for sub-millisecond anomaly detection without cloud telemetry latency.",
                "tools_and_methods": "TensorFlow Lite for Microcontrollers (TFLM), Edge Impulse, CMSIS-NN, OpenVINO, and logic analyzers.",
                "expected_impact": "IEEE Internet of Things Journal / ACM TECS publication, patentable real-time industrial telemetry edge node.",
            },
            {
                "title": "Privacy-Preserving Federated Learning & Differential Privacy for Decentralized Healthcare Systems",
                "problem_statement": "Preventing model inversion and membership inference attacks during federated aggregation of multi-hospital EHR and radiological imaging datasets.",
                "tools_and_methods": "PySyft, Flower Framework, PyTorch, Differential Privacy (Opacus), and synthetic medical data generators.",
                "expected_impact": "High-impact publication in IEEE JBHI / ACM CSUR; compliant with Indian Digital Personal Data Protection (DPDP) Act.",
            },
            {
                "title": "Hardware-Aware Efficient Vision-Language Foundation Models for Drone Aerial Surveying",
                "problem_statement": "Distilling and pruning multi-modal vision-language models (VLMs) to execute real-time object grounding and defect segmentation on embedded GPU/TPU boards.",
                "tools_and_methods": "FlashAttention, TensorRT, DeepSpeed, HuggingFace Transformers, and NVIDIA Jetson Orin Nano.",
                "expected_impact": "Direct deployment for agricultural crop monitoring and civil infrastructure inspection.",
            },
        ],
        "funding": ["MeitY R&D in Information Technology Scheme", "DST-SERB Core Research Grant (CRG)", "AICTE Research Promotion Scheme (RPS)"],
        "milestones": [
            "Month 6: Quantize and benchmark 8-bit model on hardware testbed with <50mW power dissipation.",
            "Month 12: Publish peer-reviewed paper in Q1 journal and submit project proposal to MeitY/DST.",
        ],
    },
    "electronic": {
        "domain": "Electronics & Communication Engineering",
        "frontiers": [
            {
                "title": "Energy-Harvesting Self-Powered Sub-Gigahertz LoRaWAN Nodes for Agricultural Telemetry",
                "problem_statement": "Designing sub-microwatt power management integrated circuits (PMICs) combining ambient RF and solar harvesting to sustain perpetual soil sensing.",
                "tools_and_methods": "Cadence Virtuoso / SPICE, Semtech SX1262 LoRa transceivers, MPPT energy harvesters, and vector network analyzers (VNA).",
                "expected_impact": "IEEE Transactions on Circuits and Systems publication, zero-battery maintenance smart farm sensor deployment.",
            },
            {
                "title": "Sub-Terahertz Reconfigurable Intelligent Surfaces (RIS) for 6G Wireless Telecommunication",
                "problem_statement": "Optimizing phase-shift matrices and beamforming algorithms on meta-surface arrays to eliminate non-line-of-sight signal degradation.",
                "tools_and_methods": "ANSYS HFSS, CST Studio Suite, MATLAB Phased Array System Toolbox, and millimeter-wave signal analyzers.",
                "expected_impact": "Frontier contribution to IEEE Transactions on Antennas and Propagation and DoT 6G vision consortiums.",
            },
            {
                "title": "Mixed-Signal CMOS Analog Front-End (AFE) for Wearable Continuous Bio-Impedance Spectroscopy",
                "problem_statement": "Achieving >90dB SNR and <20uW total consumption in bio-potential signal acquisition ICs for cardiovascular telemetry.",
                "tools_and_methods": "TSMC 180nm/65nm PDKs, Cadence Spectre, biomedical signal phantoms, and Keithley source measure units.",
                "expected_impact": "ICMR MedTech grant qualification and IEEE TBioCAS publication.",
            },
        ],
        "funding": ["MeitY Chips to Startup (C2S) Programme", "DST Advanced Manufacturing Technologies (AMT)", "SERB Power Grant"],
        "milestones": [
            "Month 6: Complete schematic and post-layout parasitic simulation with target SNR verified.",
            "Month 12: Prototype PCB fabricated and validated against standard biological signal generators.",
        ],
    },
    "electrical": {
        "domain": "Electrical & Electronics Engineering",
        "frontiers": [
            {
                "title": "Wide-Bandgap (GaN/SiC) Bi-Directional DC-DC Converters for Ultra-Fast EV Charging Infrastructure",
                "problem_statement": "Suppressing parasitic high dv/dt ringing and electromagnetic interference in 800V silicon carbide multi-level inverter stages.",
                "tools_and_methods": "MATLAB/Simulink Simscape Electrical, PLECS, Texas Instruments C2000 DSP, and GaN Systems half-bridge evaluation boards.",
                "expected_impact": "IEEE Transactions on Power Electronics paper; technology transfer to commercial EV charger manufacturers.",
            },
            {
                "title": "Microgrid Dynamic Stability Optimization with High Penetration of Distributed Renewable Inverters",
                "problem_statement": "Designing virtual synchronous machine (VSM) inertia emulation control algorithms to prevent frequency collapse during sudden grid islanding.",
                "tools_and_methods": "OPAL-RT / Typhoon HIL real-time digital simulators, IEEE 39-bus benchmark system, and Python-gridlabd.",
                "expected_impact": "Ministry of Power / Central Power Research Institute (CPRI) joint consultancy and IEEE TPWRS publication.",
            },
        ],
        "funding": ["Ministry of New and Renewable Energy (MNRE) R&D Programme", "DST Clean Energy Research Initiative (CERI)"],
        "milestones": [
            "Month 6: HIL hardware-in-the-loop simulation of grid fault ride-through under 50% solar penetration.",
            "Month 12: 3.3kW hardware laboratory prototype operating with >98.2% peak electrical efficiency.",
        ],
    },
    "mechanical": {
        "domain": "Mechanical Engineering",
        "frontiers": [
            {
                "title": "Digital Twin and Acoustic Emission Prognostics for Additive Manufacturing Defect Prevention",
                "problem_statement": "Correlating high-speed acoustic emission signatures with melt-pool porosity in selective laser melting (SLM) metal 3D printing.",
                "tools_and_methods": "ANSYS Additive Suite, piezoelectric contact acoustic sensors, high-speed thermal cameras, and micro-CT scanners.",
                "expected_impact": "Elsevier Additive Manufacturing / Materials & Design publication; aerospace-grade qualification roadmap.",
            },
            {
                "title": "Micro-Channel Heat Sinks with Nanofluids for High-Power Density Electronics Thermal Management",
                "problem_statement": "Optimizing bionic fractal fin architectures and two-phase boiling heat transfer coefficients for cooling 500W+ AI server processors.",
                "tools_and_methods": "ANSYS Fluent CFD, copper micro-milling, infrared thermography, and alumina/graphene water nanofluid synthesis.",
                "expected_impact": "International Journal of Heat and Mass Transfer publication; industrial cooling patent filing.",
            },
        ],
        "funding": ["DST Technology Development Programme (TDP)", "SERB CRG Mechanical Sciences", "AR&DB (Aeronautics R&D Board)"],
        "milestones": [
            "Month 6: Multi-phase CFD simulation validating 30% lower thermal resistance across varying heat fluxes.",
            "Month 12: Fabricated experimental test rig delivering steady-state temperature logging.",
        ],
    },
    "chemical": {
        "domain": "Chemical Engineering & Chemistry",
        "frontiers": [
            {
                "title": "Catalytic Valorization of Agricultural Lignocellulosic Biomass into High-Value Platform Chemicals",
                "problem_statement": "Developing bifunctional heterogeneous solid acid catalysts with high hydrothermal stability for converting bagasse/paddy straw into furfural and 5-HMF.",
                "tools_and_methods": "High-pressure batch autoclave reactors, Gas Chromatography-Mass Spectrometry (GC-MS), HPLC, and BET surface area analyzer.",
                "expected_impact": "ACS Sustainable Chemistry & Engineering publication; regional agro-waste valorization pilot project.",
            },
            {
                "title": "Forward Osmosis and Biomimetic Aquaporin Membranes for Industrial Zero Liquid Discharge (ZLD)",
                "problem_statement": "Overcoming reverse solute flux and membrane fouling during ultra-high salinity textile and tannery effluent dewatering.",
                "tools_and_methods": "Cross-flow membrane filtration test cell, SEM/EDX membrane characterization, and contact angle goniometry.",
                "expected_impact": "Bioresource Technology publication; technical proposal to Central Pollution Control Board (CPCB).",
            },
        ],
        "funding": ["DST Water Technology Initiative (WTI)", "SERB Chemical Sciences Scheme", "Ministry of Chemicals & Fertilizers R&D"],
        "milestones": [
            "Month 6: Catalyst synthesis achieving >80% selectivity at bench scale.",
            "Month 12: Continuous 100-hour membrane permeation trial with <5% flux decline.",
        ],
    },
    "civil": {
        "domain": "Civil & Structural Engineering",
        "frontiers": [
            {
                "title": "Self-Healing Geopolymer Concrete Utilizing Bacterial Microcapsules and Industrial Slags",
                "problem_statement": "Encapsulating Bacillus subtilis spores in expanded clay aggregates to achieve autonomous crack healing of micro-cracks up to 0.4mm in alkali-activated fly ash concrete.",
                "tools_and_methods": "Universal Testing Machine (UTM), ultrasonic pulse velocity (UPV), X-ray diffraction (XRD), and durability permeability cells.",
                "expected_impact": "Cement and Concrete Composites publication; carbon-negative structural materials patent.",
            },
            {
                "title": "IoT-Enabled Real-Time Vibration Telemetry and Structural Health Monitoring for Bridges and High-Rises",
                "problem_statement": "Deploying low-cost MEMS tri-axial accelerometer networks with edge modal decomposition for early seismic and fatigue damage localization.",
                "tools_and_methods": "MEMS accelerometers, LoRaWAN gateways, operational modal analysis (OMA) Python scripts, and shake table validation.",
                "expected_impact": "Journal of Civil Structural Health Monitoring publication; smart municipal infrastructure monitoring contract.",
            },
        ],
        "funding": ["DST Natural Resources Data Management System (NRDMS)", "Ministry of Road Transport & Highways (MoRTH) R&D Scheme"],
        "milestones": [
            "Month 6: Compressive strength and crack closure verification at 28 days of curing.",
            "Month 12: Full-scale beam fatigue test with sensor telemetry streaming.",
        ],
    },
    "biotechnology": {
        "domain": "Biotechnology & Life Sciences",
        "frontiers": [
            {
                "title": "CRISPR-Cas9 Base Editing Strategies for Drought-Tolerant Indigenous Crop Varieties",
                "problem_statement": "Targeting transcription factor promoter sequences without double-stranded breaks to enhance stomatal closure efficiency under severe moisture deficit.",
                "tools_and_methods": "Plant tissue culture, Sanger sequencing, RT-qPCR, greenhouse stress chambers, and chlorophyll fluorescence imaging.",
                "expected_impact": "Plant Physiology / Frontiers in Plant Science publication; high-value agricultural trait patent.",
            },
            {
                "title": "Microbial Biosurfactant Production from Food Waste for Bioremediation of Petroleum Hydrocarbons",
                "problem_statement": "Optimizing stirred-tank bioreactor agitation and foam fractionation for high-yield rhamnolipid synthesis from agro-industrial molasses.",
                "tools_and_methods": "Bioreactor fermenters (5L), surface tensiometers, thin-layer chromatography (TLC), and FTIR spectroscopy.",
                "expected_impact": "Journal of Hazardous Materials publication; environmental biotechnology technology transfer.",
            },
        ],
        "funding": ["DBT (Department of Biotechnology) R&D Scheme", "BIRAC (Biotechnology Industry Research Assistance Council) BIG Grant"],
        "milestones": [
            "Month 6: Expression validation via qPCR and 5-fold surface tension reduction in culture broth.",
            "Month 12: Soil column hydrocarbon remediation trial showing >75% degradation in 30 days.",
        ],
    },
}


def _match_department_key(dept_name: str) -> str:
    """Find the best matching knowledge base key for a department name."""
    name_lower = dept_name.lower()
    for key in ["computer", "electronic", "electrical", "mechanical", "chemical", "civil", "biotechnology"]:
        if key in name_lower:
            return key
    return "general"


def generate_single_department_roadmap(
    department_name: str,
    college_name: str,
    dept_topics: list[str],
    dept_faculty: list[str],
    all_departments: list[str] | None = None,
) -> dict[str, Any]:
    """Generate high-depth future research roadmap for a specific academic department."""
    key = _match_department_key(department_name)
    kb = DEPARTMENT_KNOWLEDGE_BASE.get(key)

    clean_name = department_name.replace("Department of ", "").strip()
    other_depts = [d for d in (all_departments or []) if d != department_name][:4]

    if kb:
        frontiers = kb["frontiers"]
        funding = kb["funding"]
        milestones = kb["milestones"]
        domain = kb["domain"]
    else:
        domain = clean_name
        frontiers = [
            {
                "title": f"Next-Generation Multi-Scale Modeling and Applied Optimization in {clean_name}",
                "problem_statement": f"Bridging theoretical physical characterization with high-throughput computational modeling to solve complex real-world {clean_name} challenges.",
                "tools_and_methods": "Scientific computing Python/C++ toolkits, specialized laboratory measurement rigs, and automated data acquisition DAQs.",
                "expected_impact": f"High-tier Q1 indexed publication in leading {clean_name} journals and regional industry collaboration.",
            },
            {
                "title": f"Data-Driven Predictive Analytics and Digital Automation for {clean_name} Systems",
                "problem_statement": f"Overcoming measurement noise and high uncertainty in experimental telemetry using modern physics-informed machine learning architectures.",
                "tools_and_methods": "Physics-Informed Neural Networks (PINNs), sensor telemetry arrays, and statistical error decomposition.",
                "expected_impact": "National grant eligibility and enhanced departmental research visibility.",
            },
        ]
        funding = ["DST-SERB Core Research Grant", "CSIR Extra-Mural Research Scheme", "AICTE Research Promotion Scheme (RPS)"]
        milestones = [
            "Month 6: Establish experimental benchmark protocols and complete preliminary baseline dataset acquisition.",
            "Month 12: Submit full research grant proposal and author two peer-reviewed conference/journal manuscripts.",
        ]

    # Interdisciplinary synergies with other departments in this college
    crossovers = []
    for od in other_depts:
        od_clean = od.replace("Department of ", "").strip()
        crossovers.append({
            "partner_department": od,
            "collaborative_topic": f"Joint Frontier Research in {clean_name} & {od_clean}",
            "rationale": f"Leverages {clean_name}'s domain foundation combined with {od_clean}'s laboratory testbeds and instrumentation.",
        })

    return {
        "department_name": department_name,
        "clean_name": clean_name,
        "domain": domain,
        "current_strengths": dept_topics[:6] if dept_topics else ["Applied Engineering", "Industrial Process Optimization"],
        "lead_faculty": dept_faculty[:6],
        "emerging_frontiers": frontiers,
        "interdisciplinary_crossovers": crossovers,
        "funding_opportunities": funding,
        "recommended_milestones": milestones,
    }


def generate_department_roadmap_with_llm(
    department_name: str,
    college_name: str,
    dept_topics: list[str],
    dept_faculty: list[str],
    all_departments: list[str] | None = None,
) -> dict[str, Any] | None:
    """Generate custom LLM-grounded research roadmap for a department if LLM configured."""
    settings = get_settings()
    if settings.llm_provider in ("none", "", None):
        return None

    clean_name = department_name.replace("Department of ", "").strip()
    other_depts = [d for d in (all_departments or []) if d != department_name][:4]

    system = (
        "You are ATLAS, a senior academic research strategist and funding evaluator. "
        "Formulate a concrete, high-depth future research roadmap for a specific university department. "
        "Rules: Propose concrete technical problems and hypotheses grounded in their faculty and topics. "
        "Return valid JSON with keys: 'domain', 'frontiers' (array of {title, problem_statement, tools_and_methods, expected_impact}), "
        "'funding' (array of strings), and 'milestones' (array of strings)."
    )
    user = (
        f"Institution: {college_name}\n"
        f"Department: {department_name}\n"
        f"Active Topics: {', '.join(dept_topics[:8])}\n"
        f"Faculty: {', '.join(dept_faculty[:6])}\n"
        "Generate 3 specialized high-impact emerging frontiers for this department to pursue next."
    )
    try:
        res = complete_json(system, user, "JSON with domain, frontiers, funding, milestones")
        frontiers = res.get("frontiers") or []
        if not frontiers:
            return None
        crossovers = []
        for od in other_depts:
            od_clean = od.replace("Department of ", "").strip()
            crossovers.append({
                "partner_department": od,
                "collaborative_topic": f"Joint Frontier Research in {clean_name} & {od_clean}",
                "rationale": f"Leverages {clean_name}'s domain foundation combined with {od_clean}'s laboratory testbeds.",
            })
        return {
            "department_name": department_name,
            "clean_name": clean_name,
            "domain": res.get("domain") or clean_name,
            "current_strengths": dept_topics[:6] if dept_topics else ["Applied Engineering"],
            "lead_faculty": dept_faculty[:6],
            "emerging_frontiers": frontiers[:3],
            "interdisciplinary_crossovers": crossovers,
            "funding_opportunities": res.get("funding") or ["DST-SERB Core Research Grant"],
            "recommended_milestones": res.get("milestones") or [
                "Month 6: Prototype testbed validation.",
                "Month 12: Q1 journal publication and grant submission.",
            ],
        }
    except Exception:
        return None


def generate_all_department_roadmaps(
    college_name: str,
    departments: list[dict[str, Any]],
    authors: list[dict[str, Any]] | None = None,
    use_llm: bool = False,
) -> list[dict[str, Any]]:
    """Generate future research roadmaps for all recognized departments in the college."""
    all_dept_names = [d.get("name", "") if isinstance(d, dict) else getattr(d, "name", "") for d in departments]
    
    # Map authors to departments
    dept_authors: dict[str, list[str]] = {}
    if authors:
        for a in authors:
            aname = a.get("name", "") if isinstance(a, dict) else getattr(a, "name", "")
            adepts = a.get("departments", []) if isinstance(a, dict) else getattr(a, "departments", [])
            for d in adepts:
                dept_authors.setdefault(d, []).append(aname)

    roadmaps = []
    for d in departments:
        d_name = d.get("name", "") if isinstance(d, dict) else getattr(d, "name", "")
        if not d_name:
            continue
        d_topics = d.get("top_topics", []) if isinstance(d, dict) else getattr(d, "top_topics", [])
        faculty = dept_authors.get(d_name, [])

        rm = None
        if use_llm:
            rm = generate_department_roadmap_with_llm(
                department_name=d_name,
                college_name=college_name,
                dept_topics=d_topics,
                dept_faculty=faculty,
                all_departments=all_dept_names,
            )
        if not rm:
            rm = generate_single_department_roadmap(
                department_name=d_name,
                college_name=college_name,
                dept_topics=d_topics,
                dept_faculty=faculty,
                all_departments=all_dept_names,
            )
        roadmaps.append(rm)

    return roadmaps
