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
    delete_contact,
    delete_contacts_by_source,
    get_contact_field_sources,
    get_weekly_progress,
    init_db,
    list_due_follow_ups,
    list_due_outreach_follow_ups,
    list_jobs,
    list_outreach,
    save_outreach,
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
from app.modules.network_manager import generate_outreach
from app.modules.post_planner import generate_post
from app.ui.auth import auth_enabled, check_credentials
from app.workflow import run_jd_workflow

st.set_page_config(page_title="LinkedIn Career Agent", layout="wide")
st.title("LinkedIn Career Agent")

if auth_enabled() and not st.session_state.get("authenticated"):
    with st.form("login_form"):
        st.subheader("Sign in")
        user_input = st.text_input("Username")
        pass_input = st.text_input("Password", type="password")
        if st.form_submit_button("Login"):
            if check_credentials(user_input, pass_input):
                st.session_state["authenticated"] = True
                st.rerun()
            else:
                st.error("Invalid username or password.")
    st.stop()

init_db()

tab_analyze, tab_tracker, tab_posts, tab_network = st.tabs(
    ["Analyze a JD", "Job tracker", "Post planner", "Network manager"]
)

with tab_analyze:
    jd_text = st.text_area("Paste the job description", height=220)
    save_to_tracker = st.checkbox("Save to tracker", value=True)
    if st.button("Analyze", type="primary"):
        if not jd_text.strip():
            st.warning("Please paste a job description first.")
        else:
            with st.spinner("Analyzing job description..."):
                try:
                    res = run_jd_workflow(jd_text, save=save_to_tracker)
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

                st.text_area("Cover note (copy)", value=res["cover_note"], height=200)
                if res.get("evidence_titles"):
                    st.caption("Based on: " + ", ".join(res["evidence_titles"]))
                if res["job_id"]:
                    st.success(f"Saved to tracker (ID: {res['job_id']}).")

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
