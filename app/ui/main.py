"""Streamlit UI for the LinkedIn Career Agent."""
from pathlib import Path
import sys

import streamlit as st

# Ensure project root is on sys.path when launched via `streamlit run app/ui/main.py`
ROOT = Path(__file__).resolve().parent.parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.db.database import (
    VALID_CONNECTION_STATUSES,
    VALID_EMAIL_ORIGINS,
    VALID_STATUSES,
    add_contact,
    authenticate_user,
    create_user,
    delete_contact,
    delete_contacts_by_source,
    get_contact_field_sources,
    get_user_profile,
    get_weekly_progress,
    init_db,
    list_due_follow_ups,
    list_due_outreach_follow_ups,
    list_jobs,
    list_listings,
    list_outreach,
    mark_listing_analyzed,
    save_listings,
    save_outreach,
    save_user_profile,
    search_contacts,
    update_contact,
    update_goal,
    update_outreach_status,
    update_status,
)
from app.modules.contact_import import (
    CONTACT_FIELDS,
    commit_import,
    decode_csv_bytes,
    detect_linkedin_connections,
    linkedin_search_links,
    preview_generic_csv,
    preview_linkedin_connections,
)
from app.modules.network_import import (
    classify_role,
    find_unfollow_candidates,
    parse_following_csv,
)
from app.modules.career_intelligence import analyze_career_history
from app.modules.form_qa import draft_application_answer
from app.modules.github_sync import sync_repos_to_knowledge
from app.modules.interview_prep import generate_prep_pack
from app.modules.network_manager import generate_outreach
from app.modules.post_planner import generate_post
from app.modules.resume_check import check_resume
from app.modules.skill_roadmap import generate_roadmap
from app.orchestrator import route_request
from app.rag.store import index_knowledge
from app.ui.auth import auth_enabled, check_credentials
from app.workflow import run_jd_workflow

st.set_page_config(page_title="LinkedIn Career Agent", layout="wide")
st.title("LinkedIn Career Agent")

if auth_enabled() and not st.session_state.get("authenticated"):
    tab_login, tab_signup = st.tabs(["Sign in", "Create account"])
    with tab_login:
        with st.form("login_form"):
            user_input = st.text_input("Username")
            pass_input = st.text_input("Password", type="password")
            if st.form_submit_button("Login"):
                db_user = authenticate_user(user_input, pass_input)
                if check_credentials(user_input, pass_input):
                    st.session_state["authenticated"] = True
                    st.session_state["user_id"] = 1
                    st.session_state["username"] = user_input
                    st.rerun()
                elif db_user:
                    st.session_state["authenticated"] = True
                    st.session_state["user_id"] = db_user["id"]
                    st.session_state["username"] = db_user["username"]
                    st.rerun()
                else:
                    st.error("Invalid username or password.")
    with tab_signup:
        with st.form("signup_form"):
            new_u = st.text_input("Choose username")
            new_p = st.text_input("Choose password (min 6 chars)", type="password")
            if st.form_submit_button("Create account"):
                try:
                    uid = create_user(new_u, new_p)
                    st.success(f"Account created (ID: {uid}). You can now sign in.")
                except Exception as exc:
                    st.error(str(exc))
    st.stop()

init_db()
CURRENT_USER_ID = int(st.session_state.get("user_id", 1))

tab_home, tab_assistant, tab_analyze, tab_find, tab_resume, tab_tracker, tab_posts, tab_network = st.tabs(
    ["Home", "Placement Assistant", "Analyze a JD", "Find jobs", "Resume check", "Job tracker", "Post planner", "Network manager"]
)

with tab_home:
    st.subheader("AI-Powered Career Intelligence & Placement Assistant")
    st.write(
        "Workflow: **Candidate Profile** -> **Discover Jobs** -> **Evaluate Match** -> "
        "**Skill Gaps** -> **Improve Resume** -> **Interview Prep** -> **Track Outcomes** -> **Career Intelligence**."
    )
    home_jobs = list_jobs(user_id=CURRENT_USER_ID)
    home_contacts = search_contacts()
    h1, h2, h3 = st.columns(3)
    h1.metric("Tracked Jobs", len(home_jobs))
    h2.metric("Saved Contacts", len(home_contacts))
    h3.metric("Interviews", sum(1 for j in home_jobs if j.get("status") == "Interview"))

    user_prof = get_user_profile(CURRENT_USER_ID)
    with st.expander("My Profile Setup (used for Match Score & Cover Notes)", expanded=(user_prof is None and CURRENT_USER_ID > 1)):
        with st.form("profile_setup_form"):
            p_name = st.text_input("Full Name", value=(user_prof or {}).get("name", ""))
            edu_d = (user_prof or {}).get("education", {})
            p_college = st.text_input("College", value=edu_d.get("college", ""))
            p_degree = st.text_input("Degree", value=edu_d.get("degree", ""))
            p_batch = st.text_input("Graduation Batch", value=edu_d.get("batch", "2027"))
            p_skills = st.text_input("Skills (comma-separated)", value=", ".join((user_prof or {}).get("skills", {}).get("core", [])))
            p_proj_name = st.text_input("Main Project Name", value=((user_prof or {}).get("projects") or [{}])[0].get("name", ""))
            p_proj_desc = st.text_area("Main Project Highlights", value="\n".join(((user_prof or {}).get("projects") or [{}])[0].get("highlights", [])))
            if st.form_submit_button("Save My Profile"):
                new_prof = {
                    "name": p_name.strip() or "Candidate",
                    "education": {"degree": p_degree.strip(), "college": p_college.strip(), "batch": p_batch.strip()},
                    "linkedin": {"headline": f"{p_degree.strip()} ({p_batch.strip()})", "about": f"{p_degree.strip()} at {p_college.strip()}"},
                    "skills": {"core": [s.strip() for s in p_skills.split(",") if s.strip()]},
                    "projects": [{"name": p_proj_name.strip(), "tech": [], "highlights": [h.strip() for h in p_proj_desc.splitlines() if h.strip()]}] if p_proj_name.strip() else [],
                    "certifications": [],
                }
                save_user_profile(CURRENT_USER_ID, new_prof)
                st.success("Profile saved!")
                st.rerun()

with tab_assistant:
    st.caption("Ask anything: analyze a JD, build a skill roadmap, draft a post, prep for an interview, or get a weekly report.")
    prompt_in = st.text_area("Your request", placeholder="e.g. Give me a 2-week roadmap for Docker and Azure", height=100)
    if st.button("Ask Assistant", type="primary"):
        if not prompt_in.strip():
            st.warning("Please enter a request.")
        else:
            with st.spinner("Thinking..."):
                try:
                    out = route_request(prompt_in)
                    st.caption(f"Routed to: `{out['action']}`")
                    res_a = out["result"]
                    if hasattr(res_a, "model_dump"):
                        st.json(res_a.model_dump())
                    elif isinstance(res_a, dict) and "cover_note" in res_a:
                        st.metric("Match Score", f"{res_a['match'].score}/100")
                        st.text_area("Cover note", value=res_a["cover_note"], height=160)
                    else:
                        st.write(res_a)
                except Exception as exc:
                    st.error(f"Assistant error: {exc}")

with tab_analyze:
    jd_text = st.text_area("Paste the job description", height=220)
    save_to_tracker = st.checkbox("Save to tracker", value=True)
    if st.button("Analyze", type="primary"):
        if not jd_text.strip():
            st.warning("Please paste a job description first.")
        else:
            with st.spinner("Analyzing job description..."):
                try:
                    res = run_jd_workflow(jd_text, save=save_to_tracker, user_id=CURRENT_USER_ID)
                except Exception as exc:
                    st.error(f"Could not analyze JD: {exc}")
                    res = None

            if res:
                jd = res["jd"]
                match = res["match"]
                tweaks = res["tweaks"]

                st.subheader(f"{jd.company or 'Company'} — {jd.role}")
                st.progress(match.score / 100)
                st.metric("Match Score", f"{match.score}/100")
                st.caption(
                    "Match score indicates profile alignment with the job description. "
                    "It does not represent the probability of selection or an interview."
                )

                comp_rows = [
                    {
                        "Skill": c.skill,
                        "JD Requirement": "Required",
                        "Candidate Evidence": c.evidence or "No evidence",
                        "Status": "Matched" if c.matched else "Missing",
                    }
                    for c in match.required
                ] + [
                    {
                        "Skill": c.skill,
                        "JD Requirement": "Preferred",
                        "Candidate Evidence": c.evidence or "No evidence",
                        "Status": "Matched" if c.matched else "Missing",
                    }
                    for c in match.nice_to_have
                ]
                if comp_rows:
                    st.dataframe(comp_rows, use_container_width=True, hide_index=True)

                if getattr(match, "language_requirements", None):
                    st.info("Language requirements: " + ", ".join(match.language_requirements))

                if getattr(match, "education_checks", None):
                    st.markdown("**Education Requirements**")
                    st.dataframe(
                        [
                            {
                                "JD Requirement": e.requirement,
                                "Your Degree (profile.json)": e.profile_degree,
                                "Status": e.status,
                            }
                            for e in match.education_checks
                        ],
                        use_container_width=True,
                        hide_index=True,
                    )

                col1, col2 = st.columns(2)
                matched_skills = [c.skill for c in match.required + match.nice_to_have if c.matched]
                missing_skills = match.missing_required + match.missing_nice
                with col1:
                    st.markdown("**Matched skills**")
                    for skill in matched_skills:
                        st.markdown(f":green[✓ {skill}]")
                with col2:
                    st.markdown("**Missing skills**")
                    if missing_skills:
                        for skill in missing_skills:
                            st.markdown(f":red[✗ {skill}]")
                    else:
                        st.write("None")

                st.markdown("**Headline suggestion**")
                st.info(tweaks.headline_suggestion)

                st.markdown("**About additions**")
                for line in tweaks.about_additions:
                    st.write(f"- {line}")

                st.markdown("**Projects to feature**")
                st.write(", ".join(tweaks.projects_to_feature))

                if tweaks.learn_next:
                    st.markdown("**Learn next**")
                    for item in tweaks.learn_next:
                        st.write(f"- {item}")

                if missing_skills:
                    with st.expander("2-4 Week Skill Roadmap for Missing Skills"):
                        if st.button("Generate skill roadmap", key="gen_roadmap_btn"):
                            with st.spinner("Building 2-4 week roadmap..."):
                                try:
                                    rm = generate_roadmap(missing_skills, role=jd.role)
                                    for w in rm.weeks:
                                        st.markdown(f"**{w.week}** — {', '.join(w.focus_skills)}")
                                        st.write("Free resources: " + "; ".join(w.free_resources))
                                        st.write(f"Mini project: {w.mini_project}")
                                except Exception as exc:
                                    st.error(f"Could not generate roadmap: {exc}")

                st.text_area("Cover note (copy)", value=res["cover_note"], height=200)
                if res.get("evidence_titles"):
                    st.caption("Based on: " + ", ".join(res["evidence_titles"]))
                if res["job_id"]:
                    st.success(f"Saved to tracker (ID: {res['job_id']}).")

    with st.expander("Application Form Q&A Helper (Naukri / Greenhouse / Lever)"):
        qa_comp = st.text_input("Company (optional)", key="qa_comp")
        qa_role = st.text_input("Role (optional)", key="qa_role")
        qa_q = st.text_area("Paste portal question", placeholder="e.g. Why do you want to join us? / Describe your key project.", key="qa_q")
        if st.button("Draft answer", key="qa_btn"):
            try:
                ans = draft_application_answer(qa_q, company=qa_comp, role=qa_role)
                st.text_area("Draft answer (review before pasting)", value=ans, height=140, key="qa_ans")
            except Exception as exc:
                st.error(str(exc))

with tab_find:
    from app.jobs_api import adzuna, greenhouse, lever, remotive

    c_src, c_kw, c_loc = st.columns(3)
    src_choice = c_src.selectbox("Source", ["Remotive", "Adzuna", "Greenhouse", "Lever"])
    kw_query = c_kw.text_input("Keywords", value="software engineer fresher")
    loc_query = c_loc.text_input("Location (optional)", placeholder="e.g. Chennai, India, Remote")

    board_or_slug = ""
    if src_choice in ("Greenhouse", "Lever"):
        board_or_slug = st.text_input(
            "Board token / Company slug",
            placeholder="e.g. stripe (Greenhouse) or netflix (Lever)",
        )
    fresher_only = st.checkbox("Fresher / entry-level only", value=True)

    if st.button("Fetch jobs"):
        with st.spinner(f"Fetching from {src_choice}..."):
            try:
                if src_choice == "Remotive":
                    fetched = remotive.search(kw_query, loc_query)
                elif src_choice == "Adzuna":
                    fetched = adzuna.search(kw_query, loc_query)
                elif src_choice == "Greenhouse":
                    fetched = greenhouse.search(kw_query, loc_query, board_token=board_or_slug)
                else:
                    fetched = lever.search(kw_query, loc_query, company_slug=board_or_slug)
                save_listings(fetched)
                st.success(f"Fetched {len(fetched)} listings from {src_choice}.")
            except Exception as exc:
                st.error(str(exc))

    if src_choice == "Remotive":
        st.caption("Attribution: Jobs by Remotive (https://remotive.com)")
    elif src_choice == "Adzuna":
        st.caption("Attribution: Jobs by Adzuna")

    cached_listings = list_listings(source=src_choice.lower(), fresher_only=fresher_only)
    if cached_listings:
        for item in cached_listings[:20]:
            hint_txt = f"Fresher ({item['matched_keyword']})" if item["fresher_hint"] else "General"
            with st.expander(f"{item['title']} — {item['company']} ({item['location'] or 'Remote'}) [{hint_txt}]"):
                st.write(f"Posted: {item['posted_at'] or 'N/A'} | [Open posting]({item['url']})")
                st.write(item["description"][:400] + ("..." if len(item["description"]) > 400 else ""))
                if st.button("Analyze with my profile", key=f"ana_list_{item['id']}"):
                    with st.spinner("Analyzing listing..."):
                        try:
                            res_l = run_jd_workflow(item["description"], save=True)
                            if res_l.get("job_id"):
                                mark_listing_analyzed(item["id"], res_l["job_id"])
                            st.success(f"Match Score: {res_l['match'].score}/100 (Saved to tracker #{res_l['job_id']})")
                            st.text_area("Cover note", value=res_l["cover_note"], height=160, key=f"cn_{item['id']}")
                        except Exception as exc:
                            st.error(f"Analysis failed: {exc}")
    else:
        st.info("No cached listings for this filter yet. Click Fetch jobs above.")

with tab_resume:
    from app.modules.jd_parser import parse_jd

    res_text = st.text_area("Paste your resume text", height=200)
    res_jd = st.text_area("Paste target job description", height=150, key="res_jd_input")
    if st.button("Check resume"):
        if not res_text.strip() or not res_jd.strip():
            st.warning("Please paste both your resume text and the job description.")
        else:
            with st.spinner("Checking resume against JD..."):
                try:
                    parsed_r_jd = parse_jd(res_jd)
                    r_out = check_resume(res_text, parsed_r_jd)
                    c1, c2 = st.columns(2)
                    c1.markdown("**Matched keywords**")
                    c1.write(", ".join(r_out.matched_keywords) or "None")
                    c2.markdown("**Missing keywords**")
                    c2.write(", ".join(r_out.missing_keywords) or "None")
                    if r_out.ats_warnings:
                        st.warning("ATS checks:\n- " + "\n- ".join(r_out.ats_warnings))
                    st.markdown("**Tailored project bullets (from profile.json)**")
                    for proj, bullets in r_out.tailored_bullets.items():
                        st.markdown(f"**{proj}**")
                        for b in bullets:
                            st.write(f"- {b}")
                except Exception as exc:
                    st.error(f"Resume check failed: {exc}")

    with st.expander("Sync GitHub Public Repos to Knowledge Base"):
        gh_user = st.text_input("GitHub username", value="EPriyadharshini")
        if st.button("Sync GitHub repos"):
            try:
                cnt = sync_repos_to_knowledge(gh_user)
                indexed = index_knowledge()
                st.success(f"Synced {cnt} public repos and indexed {indexed} new/changed RAG chunks.")
            except Exception as exc:
                st.error(str(exc))

with tab_tracker:
    due = list_due_follow_ups(days_ahead=7)
    if due:
        st.info(
            f"Upcoming follow-ups ({len(due)}): "
            + ", ".join(f"#{j['id']} {j['company'] or 'Company'} ({j['follow_up_date']})" for j in due)
        )
    jobs = list_jobs()
    if not jobs:
        st.info("No saved jobs yet. Analyze a JD to add one.")
    else:
        rows = [
            {
                "ID": j["id"],
                "Company": j["company"] or "-",
                "Role": j["role"],
                "Score": f"{j['match_score']}/100",
                "Status": j["status"],
                "Follow-up": j["follow_up_date"],
            }
            for j in jobs
        ]
        st.dataframe(rows, use_container_width=True, hide_index=True)

        with st.expander("Career Analytics & Evaluation Dashboard"):
            import json as _json

            scores = [j["match_score"] for j in jobs if j.get("match_score") is not None]
            avg_score = round(sum(scores) / len(scores), 1) if scores else 0
            c_m1, c_m2, c_m3 = st.columns(3)
            c_m1.metric("Total Applications", len(jobs))
            c_m2.metric("Average Match Score", f"{avg_score}/100")
            c_m3.metric("Interviews", sum(1 for j in jobs if j["status"] == "Interview"))

            skill_counts: dict[str, int] = {}
            for j in jobs:
                try:
                    for s in _json.loads(j.get("missing_skills") or "[]"):
                        skill_counts[s] = skill_counts.get(s, 0) + 1
                except Exception:
                    pass
            if skill_counts:
                st.markdown("**Top Missing Skills Across JDs**")
                st.bar_chart(dict(sorted(skill_counts.items(), key=lambda x: x[1], reverse=True)[:10]))

            intel = analyze_career_history(jobs)
            st.markdown("**Career Intelligence Recommendations**")
            for rec in intel["recommendations"]:
                st.write(f"- {rec}")

            eval_dir = ROOT / "eval" / "results"
            if (eval_dir / "baseline.json").exists() and (eval_dir / "rag.json").exists():
                b_ev = _json.loads((eval_dir / "baseline.json").read_text(encoding="utf-8"))
                r_ev = _json.loads((eval_dir / "rag.json").read_text(encoding="utf-8"))
                st.markdown("**Evaluation: Baseline vs RAG**")
                st.dataframe(
                    [
                        {"Metric": "Unsupported-claim rate", "Baseline": b_ev["unsupported_claim_rate"], "RAG": r_ev["unsupported_claim_rate"]},
                        {"Metric": "Wrong-project rate", "Baseline": b_ev["wrong_project_rate"], "RAG": r_ev["wrong_project_rate"]},
                        {"Metric": "Max score diff", "Baseline": b_ev["max_score_diff"], "RAG": r_ev["max_score_diff"]},
                        {"Metric": "Avg latency (sec/JD)", "Baseline": b_ev["avg_latency_sec"], "RAG": r_ev["avg_latency_sec"]},
                    ],
                    use_container_width=True,
                    hide_index=True,
                )

        st.subheader("Update status")
        job_options = {f"#{j['id']} {j['company'] or 'Company'} - {j['role']}": j["id"] for j in jobs}
        selected_label = st.selectbox("Select job", list(job_options.keys()))
        new_status = st.selectbox("New status", list(VALID_STATUSES))
        if st.button("Update status"):
            update_status(job_options[selected_label], new_status)
            st.success("Status updated.")
            st.rerun()

        st.subheader("Saved cover notes")
        for j in jobs:
            with st.expander(f"#{j['id']} {j['company'] or 'Company'} — {j['role']} ({j['status']})"):
                st.write(j["cover_note"] or "No cover note saved.")
                if st.button("Generate interview prep pack", key=f"prep_{j['id']}"):
                    with st.spinner("Generating prep pack..."):
                        try:
                            pack = generate_prep_pack(j["company"] or "", j["role"], j.get("jd_text", ""))
                            st.markdown("**60-Second Intro Pitch**")
                            st.info(pack.intro_pitch)
                            st.markdown("**Core Topics to Revise**")
                            st.write(", ".join(pack.core_topics))
                            st.markdown("**Expected Questions & Outlines**")
                            for idx_q, q in enumerate(pack.questions, 1):
                                st.write(f"**Q{idx_q}: {q.question}**")
                                st.caption(q.answer_outline)
                        except Exception as exc:
                            st.error(f"Could not generate prep pack: {exc}")

with tab_posts:
    topic = st.text_input("Post topic (e.g. What I learned building TestGen)")
    if st.button("Generate post"):
        if not topic.strip():
            st.warning("Please enter a topic first.")
        else:
            with st.spinner("Drafting LinkedIn post..."):
                try:
                    draft = generate_post(topic)
                except Exception as exc:
                    st.error(f"Could not generate post: {exc}")
                    draft = None
            if draft:
                full_post = f"{draft.hook}\n\n{draft.body}\n\n{' '.join(draft.hashtags)}"
                st.text_area("LinkedIn post draft (copy)", value=full_post, height=240)

with tab_network:
    net_sub = st.radio(
        "Section",
        ["Draft & Suggest", "Connections", "Outreach tracker", "Following audit", "Weekly goals"],
        horizontal=True,
    )

    if net_sub == "Draft & Suggest":
        col_a, col_b, col_c = st.columns(3)
        with col_a:
            target_company = st.text_input("Target company", placeholder="e.g. Capgemini")
        with col_b:
            target_role = st.text_input("Target role", placeholder="e.g. Software Engineer")
        with col_c:
            contact_role = st.selectbox("Contact role", ["Recruiter", "Software Engineer", "Hiring Manager"])

        if target_company.strip():
            existing = search_contacts(filters={"company": target_company.strip()})
            if existing:
                st.success(f"Existing contacts at {target_company.strip()} ({len(existing)}):")
                for c in existing[:5]:
                    st.write(f"- {c['name']} — {c['job_title']} ({c['source']})")
            st.markdown("**Manual LinkedIn search links (open manually):**")
            for label, url in linkedin_search_links(target_company, target_role):
                st.markdown(f"- [{label}]({url})")
            with st.expander("Other legitimate ways to find contacts"):
                st.write("- College placement cell & alumni directory")
                st.write("- Official company career events & hackathons")
                st.write("- Technical communities & open-source meetups")

        if st.button("Draft outreach"):
            if not target_company.strip() or not target_role.strip():
                st.warning("Please enter both target company and role.")
            else:
                with st.spinner("Drafting outreach messages..."):
                    try:
                        st.session_state["last_outreach"] = generate_outreach(target_company, target_role, contact_role)
                    except Exception as exc:
                        st.error(f"Could not draft outreach: {exc}")

        outreach = st.session_state.get("last_outreach")
        if outreach:
            st.text_area("Connection request note (max 300 chars)", value=outreach.connection_note, height=100)
            st.text_area("Follow-up DM", value=outreach.follow_up_dm, height=160)
            person_name = st.text_input("Contact name (to save to outreach tracker)", placeholder="e.g. Ananya R")
            msg_type = st.selectbox("Message type", ["connection note", "referral request", "follow-up", "thank-you"])
            if st.button("Save to outreach tracker"):
                oid = save_outreach(
                    person_name or contact_role,
                    target_company,
                    target_role,
                    msg_type,
                    outreach.connection_note if msg_type == "connection note" else outreach.follow_up_dm,
                )
                st.success(f"Saved outreach #{oid} (Not sent).")

    elif net_sub == "Connections":
        uploaded = st.file_uploader("Upload contacts CSV (LinkedIn Connections.csv or generic, max 5 MB)", type=["csv"])
        if uploaded is not None:
            try:
                raw_rows = decode_csv_bytes(uploaded.getvalue())
                li_idx = detect_linkedin_connections(raw_rows)
                preview = None
                if li_idx is not None:
                    st.info("Detected LinkedIn Connections.csv format.")
                    preview = preview_linkedin_connections(raw_rows, li_idx)
                elif raw_rows:
                    headers = [h.strip() for h in raw_rows[0]]
                    src_label = st.text_input("Source label", value="Apollo")
                    origin_choice = st.selectbox("Email origin (if CSV has emails)", list(VALID_EMAIL_ORIGINS))
                    mapping = {}
                    cols_ui = st.columns(3)
                    for idx_f, field in enumerate(CONTACT_FIELDS):
                        with cols_ui[idx_f % 3]:
                            default_opt = next((h for h in headers if h.lower() == field.replace("_", " ")), "")
                            opts = [""] + headers
                            mapping[field] = st.selectbox(
                                f"Map {field}", opts, index=opts.index(default_opt) if default_opt in opts else 0, key=f"map_{field}"
                            )
                    preview = preview_generic_csv(headers, raw_rows[1:], mapping, src_label, origin_choice)

                if preview:
                    st.write(
                        f"Total: {preview['total']} | Valid: {preview['valid_count']} | "
                        f"Invalid: {preview['invalid_count']} | Duplicates: {preview['duplicates_count']}"
                    )
                    if preview["preview"]:
                        st.dataframe(preview["preview"], use_container_width=True, hide_index=True)
                    if st.button("Import validated contacts"):
                        res_imp = commit_import(preview["valid_rows"])
                        st.success(
                            f"Imported: {res_imp['created']} created, {res_imp['updated']} updated, {res_imp['skipped']} skipped."
                        )
                        st.rerun()
            except Exception as exc:
                st.error(f"Import failed: {exc}")

        with st.expander("Add contact manually"):
            with st.form("add_contact_form"):
                mc_name = st.text_input("Name *")
                mc_comp = st.text_input("Company")
                mc_title = st.text_input("Job title")
                mc_skills = st.text_input("Skills")
                mc_url = st.text_input("Profile URL (https://...)")
                mc_email = st.text_input("Email")
                mc_origin = st.selectbox("Email origin (required if email set)", [""] + list(VALID_EMAIL_ORIGINS))
                mc_consent = st.text_input("Consent note")
                mc_loc = st.text_input("Location")
                mc_met = st.text_input("Where met")
                mc_notes = st.text_area("Notes")
                if st.form_submit_button("Add contact"):
                    try:
                        cid, status_add = add_contact(
                            {
                                "name": mc_name,
                                "company": mc_comp,
                                "job_title": mc_title,
                                "skills": mc_skills,
                                "profile_url": mc_url,
                                "email": mc_email,
                                "email_origin": mc_origin,
                                "consent_note": mc_consent,
                                "location": mc_loc,
                                "where_met": mc_met,
                                "notes": mc_notes,
                                "source": "Manual",
                            }
                        )
                        st.success(f"Contact #{cid} ({status_add}).")
                        st.rerun()
                    except Exception as exc:
                        st.error(str(exc))

        all_contacts = search_contacts()
        f1, f2, f3 = st.columns(3)
        search_q = f1.text_input("Search name, company, title, skills")
        src_filter = f2.selectbox("Filter by source", ["All"] + sorted({c["source"] for c in all_contacts if c["source"]}))
        stat_filter = f3.selectbox("Filter by status", ["All"] + list(VALID_CONNECTION_STATUSES))

        contacts = search_contacts(search_q, {"source": src_filter, "connection_status": stat_filter})
        if contacts:
            roles_count: dict[str, int] = {}
            for c in contacts:
                rg = classify_role(c["job_title"])
                roles_count[rg] = roles_count.get(rg, 0) + 1
            st.info(
                f"Total: {len(contacts)} | Students: {roles_count.get('Student', 0)} | "
                f"Recruiters: {roles_count.get('Recruiter/HR', 0)} | Engineers: {roles_count.get('Engineer', 0)}"
            )
            st.dataframe(
                [
                    {
                        "ID": c["id"],
                        "Name": c["name"],
                        "Company": c["company"],
                        "Job Title": c["job_title"],
                        "Location": c["location"],
                        "Status": c["connection_status"],
                        "Source": c["source"],
                        "Email Origin": c["email_origin"] or "no email",
                    }
                    for c in contacts
                ],
                use_container_width=True,
                hide_index=True,
            )

            sel_id = st.selectbox("Inspect / Edit / Delete contact ID", [c["id"] for c in contacts])
            sel = next(c for c in contacts if c["id"] == sel_id)
            f_sources = get_contact_field_sources(sel_id)
            st.caption("Field sources: " + (", ".join(f"{k} ({v})" for k, v in f_sources.items()) or "None"))
            if sel["consent_note"]:
                st.caption(f"Consent note: {sel['consent_note']}")
            with st.expander("Edit or delete selected contact"):
                with st.form(f"edit_c_{sel_id}"):
                    en = st.text_input("Name", value=sel["name"])
                    ec = st.text_input("Company", value=sel["company"])
                    et = st.text_input("Job title", value=sel["job_title"])
                    es = st.selectbox("Status", list(VALID_CONNECTION_STATUSES), index=list(VALID_CONNECTION_STATUSES).index(sel["connection_status"]) if sel["connection_status"] in VALID_CONNECTION_STATUSES else 0)
                    if st.form_submit_button("Save changes"):
                        update_contact(sel_id, {**sel, "name": en, "company": ec, "job_title": et, "connection_status": es})
                        st.success("Updated.")
                        st.rerun()
                if st.button("Confirm delete contact", key=f"del_c_{sel_id}"):
                    delete_contact(sel_id)
                    st.success("Deleted.")
                    st.rerun()

            if src_filter != "All" and st.button(f"Delete all contacts from '{src_filter}'"):
                deleted_n = delete_contacts_by_source(src_filter)
                st.success(f"Deleted {deleted_n} contacts from {src_filter}.")
                st.rerun()
        else:
            st.info("No contacts found.")

    elif net_sub == "Outreach tracker":
        due_o = list_due_outreach_follow_ups(days_ahead=5)
        if due_o:
            st.warning(f"Due outreach follow-ups: {len(due_o)}")
        items = list_outreach()
        if not items:
            st.info("No outreach drafts saved yet.")
        else:
            for o in items:
                with st.expander(f"#{o['id']} {o['person_name']} @ {o['company']} — {o['reply_status']}"):
                    st.write(o["message_text"])
                    c1, c2 = st.columns(2)
                    if c1.button("Mark Sent (+5d follow-up)", key=f"sent_{o['id']}"):
                        update_outreach_status(o["id"], "Sent")
                        st.rerun()
                    if c2.button("Mark Replied", key=f"rep_{o['id']}"):
                        update_outreach_status(o["id"], "Replied")
                        st.rerun()

    elif net_sub == "Following audit":
        st.caption("Upload Following.csv to find accounts to unfollow manually on LinkedIn.")
        f_up = st.file_uploader("Upload LinkedIn Following.csv", type=["csv"], key="following_csv")
        kw_input = st.text_input("Target keywords (comma-separated)", value="AI, Data Science, Python, Java, Software, Engineering")
        if f_up is not None:
            try:
                rows = parse_following_csv(f_up.getvalue())
                audited = find_unfollow_candidates(rows, kw_input.split(","))
                candidates = [r for r in audited if r["unfollow_candidate"]]
                st.write(f"Found {len(candidates)} unfollow candidates out of {len(audited)}.")
                st.dataframe(audited, use_container_width=True, hide_index=True)
                csv_out = "name,raw\n" + "\n".join(f"\"{c['name']}\",\"{c['raw']}\"" for c in candidates)
                st.download_button("Download unfollow candidates CSV", csv_out, "unfollow_candidates.csv", "text/csv")
            except Exception as exc:
                st.error(f"Could not parse Following.csv: {exc}")

    elif net_sub == "Weekly goals":
        prog = get_weekly_progress()
        st.caption(f"Week starting {prog['week_start']}")
        st.progress(min(1.0, prog["conn_done"] / max(1, prog["conn_target"])))
        st.write(f"Connection requests: {prog['conn_done']} / {prog['conn_target']}")
        st.progress(min(1.0, prog["ref_done"] / max(1, prog["ref_target"])))
        st.write(f"Referral messages: {prog['ref_done']} / {prog['ref_target']}")
        st.progress(min(1.0, prog["posts_done"] / max(1, prog["posts_target"])))
        st.write(f"Posts: {prog['posts_done']} / {prog['posts_target']}")
        with st.form("goals_form"):
            ct = st.number_input("Connection requests target", min_value=1, value=prog["conn_target"])
            rt = st.number_input("Referral messages target", min_value=1, value=prog["ref_target"])
            pt = st.number_input("Posts target", min_value=1, value=prog["posts_target"])
            pd_done = st.number_input("Posts done this week", min_value=0, value=prog["posts_done"])
            if st.form_submit_button("Save goals"):
                update_goal(int(ct), int(rt), int(pt), int(pd_done))
                st.success("Goals updated.")
                st.rerun()
