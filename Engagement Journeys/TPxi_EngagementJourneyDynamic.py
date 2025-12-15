#roles=Edit

#####################################################################
# Dynamic Engagement Journeys Report - Email Edition
#####################################################################
# Purpose: Comprehensive report on individuals with engagement metrics, and actionable insights
#
# Features:
# 1. People listings with photos and contact info
# 2. Connection pathways (how they found us)
# 3. Ministry involvement and next steps
# 4. Follow-up status tracking
# 5. Beautiful HTML email format
#
# Configuration: Update email recipients and date ranges below

# written by: Ben Swaby
# modified by: ChatGPT and Sam
# email: bswaby@fbchtn.org
#####################################################################

# ===== CONFIGURATION =====
class Config:
    # Email settings
    EMAIL_SAVED_QUERY = "TouchPoint Team TEST"  # Name of saved query with recipients
    EMAIL_FROM_ADDRESS = "admin@churchatthemill.com"
    EMAIL_FROM_NAME = "Engagement Journey Guru"
    EMAIL_FROM_ID = 22573  # PeopleId of sender
    EMAIL_SUBJECT = "Engagement Journeys"
    
    # Report settings
    DAYS_BACK = 30  # Look back this many days for new members
    INCLUDE_PHOTOS = True
    PHOTO_SIZE = 100  # pixels
    
    # Member status IDs (adjust for your church)
    NEW_MEMBER_STATUS_ID = 10  # Typically 10 = Member
    
    # Campus filtering (0 = all campuses)
    CAMPUS_ID = 0
    
    # Ministry categories to track
    TRACK_MINISTRIES = ["Adult Small Groups", "Serve Teams", "Classes"]
    
    
    # Feature toggles
    SHOW_CONNECTION_PATHWAYS = True  # Show/hide "How They Found Us" section
    SHOW_ENGAGEMENT_PROGRESSION = True  # Show engagement journey tracking

    # === New: alternative filter modes ===
    # 'date' = original behavior (Join/Baptism date window)
    # 'tag'  = pull people in a specific TouchPoint Tag (ignores date filters)
    # 'currenttag' = pull everyone in the TouchPoint user's active tag
    FILTER_MODE = 'currenttag'
    TAG_ID = 380372  # Only used when FILTER_MODE == 'tag'
    
    # Active Tag controls
    PREFER_ACTIVE_TAG = True  # If False, always use TAG_ID
    ACTIVE_TAG_NAME_EXPECTED = ""  # Leave blank to trust whatever Active Tag (@qtagid) is set in the Blue Toolbar

    # Ignore Temporary/Ad-hoc tags (e.g., search-generated)
    IGNORE_TEMP_TAGS = True
    TEMP_TAG_NAME_PREFIXES = ['zz', 'tmp', 'temp_']
    
    
    # Baptism hour tracking
    SHOW_BAPTISM_HOUR = True  # Show baptism service/hour if available
    BAPTISM_HOUR_EXTRA_VALUE = "BaptismHour"  # Name of extra value field

# Set page header
model.Header = "Engagement Journey Report"
q.BlueToolbarReport("name2")  # Required marker so this script can run from the Blue Toolbar

def main():
    """Main execution function"""
    try:
        # Calculate date range
        end_date = model.DateTime
        if Config.FILTER_MODE == 'date':
            # Use SQL to calculate start date
            start_date_str = q.QuerySqlScalar("""
                SELECT CONVERT(varchar, DATEADD(day, -{}, GETDATE()), 120)
            """.format(Config.DAYS_BACK))
            # Get new members using date strings
            new_members = get_new_members(start_date_str, model.DateTime.ToString("yyyy-MM-dd"))
        elif Config.FILTER_MODE == 'tag':
            # Tag mode: ignore date range; pull everyone currently in the tag
            start_date_str = ''
            new_members = get_people_by_tag(Config.TAG_ID)
        elif Config.FILTER_MODE == 'currenttag':
            # Current Tag mode: use the user's active tag selection
            start_date_str = ''
            new_members = get_people_in_current_tag()
        else:
            # Fallback to original behavior
            start_date_str = q.QuerySqlScalar("""
                SELECT CONVERT(varchar, DATEADD(day, -{}, GETDATE()), 120)
            """.format(Config.DAYS_BACK))
            new_members = get_new_members(start_date_str, model.DateTime.ToString("yyyy-MM-dd"))
        
        if not new_members:
            # Still render a minimal report (do not return early)
            pass
        html_content = generate_html_report(new_members, start_date_str, model.DateTime.ToString("yyyy-MM-dd"))
        
        # Display report
        print(html_content)
        
        # Optionally send email
        if getattr(model.Data, 'send_email', '') == "true":
            send_report_email(html_content, start_date_str, model.DateTime.ToString("yyyy-MM-dd"))
            print('<div class="alert alert-success">Report emailed to saved query: {}</div>'.format(Config.EMAIL_SAVED_QUERY))
        
    except Exception as e:
        print('<div class="alert alert-danger">Error generating report: {}</div>'.format(str(e)))
        if model.UserIsInRole("Developer"):
            import traceback
            print('<pre>{}</pre>'.format(traceback.format_exc()))

def get_new_members(start_date, end_date):
    """Get all new members in date range with comprehensive data - includes both JoinDate and BaptismDate criteria"""
    sql = """
    SELECT 
        p.PeopleId,
        p.Name2 AS FullName,
        p.FirstName,
        p.LastName,
        p.NickName,
        p.EmailAddress,
        p.CellPhone,
        p.HomePhone,
        p.PrimaryAddress,
        p.PrimaryCity,
        p.PrimaryState,
        p.PrimaryZip,
        p.Age,
        p.GenderId,
        p.MaritalStatusId,
        ms.Description AS MaritalStatus,
        p.FamilyId,
        pic.MediumUrl AS PhotoUrl,
        p.CampusId,
        c.Description AS Campus,
        p.JoinDate,
        p.DecisionTypeId,
        dt.Description AS DecisionType,
        p.NewMemberClassStatusId,
        p.BaptismStatusId,
        p.BaptismDate,
        p.WeddingDate,
        p.CreatedDate,
        -- Calculate days since the qualifying event
        CASE 
            WHEN p.JoinDate >= '{1}' AND p.JoinDate < DATEADD(day, 1, '{2}') AND p.BaptismDate >= '{1}' AND p.BaptismDate < DATEADD(day, 1, '{2}') 
                THEN DATEDIFF(day, CASE WHEN p.JoinDate <= p.BaptismDate THEN p.JoinDate ELSE p.BaptismDate END, GETDATE())
            WHEN p.JoinDate >= '{1}' AND p.JoinDate < DATEADD(day, 1, '{2}') THEN DATEDIFF(day, p.JoinDate, GETDATE())
            WHEN p.BaptismDate >= '{1}' AND p.BaptismDate < DATEADD(day, 1, '{2}') THEN DATEDIFF(day, p.BaptismDate, GETDATE())
            ELSE 0
        END AS DaysSinceJoining,
        fp.Description AS FamilyPosition,
        ISNULL(o.Description, 'Not Specified') AS Origin,
        -- Track which events qualify
        CASE 
            WHEN p.JoinDate >= '{1}' AND p.JoinDate < DATEADD(day, 1, '{2}') THEN 1 ELSE 0 
        END AS JoinDateInRange,
        CASE 
            WHEN p.BaptismDate >= '{1}' AND p.BaptismDate < DATEADD(day, 1, '{2}') THEN 1 ELSE 0 
        END AS BaptismDateInRange
    FROM People p
    LEFT JOIN lookup.MaritalStatus ms ON p.MaritalStatusId = ms.Id
    LEFT JOIN lookup.Campus c ON p.CampusId = c.Id
    LEFT JOIN lookup.DecisionType dt ON p.DecisionTypeId = dt.Id
    LEFT JOIN lookup.FamilyPosition fp ON p.PositionInFamilyId = fp.Id
    LEFT JOIN lookup.Origin o ON p.OriginId = o.Id
    LEFT JOIN Picture pic ON p.PictureId = pic.PictureId
    WHERE p.MemberStatusId = {0}
      AND (
          (p.JoinDate >= '{1}' AND p.JoinDate < DATEADD(day, 1, '{2}'))
          OR 
          (p.BaptismDate >= '{1}' AND p.BaptismDate < DATEADD(day, 1, '{2}'))
      )
      AND p.IsDeceased = 0
    """

    # Add campus filter if specified
    if Config.CAMPUS_ID > 0:
        sql += " AND p.CampusId = {}".format(Config.CAMPUS_ID)
    
    sql += " ORDER BY p.LastName, p.FirstName"
    
    return q.QuerySql(sql.format(
        Config.NEW_MEMBER_STATUS_ID,
        start_date[:10],  # Extract date portion if datetime string
        end_date[:10]     # Extract date portion if datetime string
    ))

def get_people_by_tag(tag_id):
    """Get people by Tag (TouchPoint TagId). Mirrors columns used by render_member_info()."""
    sql = """
    SELECT 
        p.PeopleId,
        p.Name2 AS FullName,
        p.FirstName,
        p.LastName,
        p.NickName,
        p.EmailAddress,
        p.CellPhone,
        p.HomePhone,
        p.PrimaryAddress,
        p.PrimaryCity,
        p.PrimaryState,
        p.PrimaryZip,
        p.Age,
        p.GenderId,
        p.MaritalStatusId,
        ms.Description AS MaritalStatus,
        p.FamilyId,
        pic.MediumUrl AS PhotoUrl,
        p.CampusId,
        c.Description AS Campus,
        p.JoinDate,
        p.DecisionTypeId,
        dt.Description AS DecisionType,
        p.NewMemberClassStatusId,
        p.BaptismStatusId,
        p.BaptismDate,
        p.WeddingDate,
        p.CreatedDate,
        -- Synthetic fields expected elsewhere in the template
        0 AS DaysSinceJoining,
        fp.Description AS FamilyPosition,
        ISNULL(o.Description, 'Not Specified') AS Origin,
        0 AS JoinDateInRange,
        0 AS BaptismDateInRange
    FROM TagPerson tp
    JOIN People p ON tp.PeopleId = p.PeopleId
    LEFT JOIN lookup.MaritalStatus ms ON p.MaritalStatusId = ms.Id
    LEFT JOIN lookup.Campus c ON p.CampusId = c.Id
    LEFT JOIN lookup.DecisionType dt ON p.DecisionTypeId = dt.Id
    LEFT JOIN lookup.FamilyPosition fp ON p.PositionInFamilyId = fp.Id
    LEFT JOIN lookup.Origin o ON p.OriginId = o.Id
    LEFT JOIN Picture pic ON p.PictureId = pic.PictureId
    WHERE tp.Id = {0}
      AND p.IsDeceased = 0
    ORDER BY p.LastName, p.FirstName
    """.format(tag_id)
    return q.QuerySql(sql)

def get_people_in_current_tag():
    """Get people from the Blue Toolbar's current selection (via @BlueToolbarTagId), falling back to Config.TAG_ID if not present."""
    sql = """
    SELECT 
        p.PeopleId,
        p.Name2 AS FullName,
        p.FirstName,
        p.LastName,
        p.NickName,
        p.EmailAddress,
        p.CellPhone,
        p.HomePhone,
        p.PrimaryAddress,
        p.PrimaryCity,
        p.PrimaryState,
        p.PrimaryZip,
        p.Age,
        p.GenderId,
        p.MaritalStatusId,
        ms.Description AS MaritalStatus,
        p.FamilyId,
        pic.MediumUrl AS PhotoUrl,
        p.CampusId,
        c.Description AS Campus,
        p.JoinDate,
        p.DecisionTypeId,
        dt.Description AS DecisionType,
        p.NewMemberClassStatusId,
        p.BaptismStatusId,
        p.BaptismDate,
        p.WeddingDate,
        p.CreatedDate,
        -- Synthetic fields expected elsewhere in the template
        0 AS DaysSinceJoining,
        fp.Description AS FamilyPosition,
        ISNULL(o.Description, 'Not Specified') AS Origin,
        0 AS JoinDateInRange,
        0 AS BaptismDateInRange
    FROM People p
    JOIN TagPerson tp 
        ON tp.PeopleId = p.PeopleId
       AND tp.Id = ISNULL(@BlueToolbarTagId, {fallback_tag})
    LEFT JOIN lookup.MaritalStatus ms ON p.MaritalStatusId = ms.Id
    LEFT JOIN lookup.Campus c ON p.CampusId = c.Id
    LEFT JOIN lookup.DecisionType dt ON p.DecisionTypeId = dt.Id
    LEFT JOIN lookup.FamilyPosition fp ON p.PositionInFamilyId = fp.Id
    LEFT JOIN lookup.Origin o ON p.OriginId = o.Id
    LEFT JOIN Picture pic ON p.PictureId = pic.PictureId
    WHERE p.IsDeceased = 0
    ORDER BY p.LastName, p.FirstName
    """.format(fallback_tag=int(Config.TAG_ID))
    return q.QuerySql(sql)

def get_member_involvements(people_id):
    """Get ministry involvements for a member"""
    sql = """
    SELECT 
        o.OrganizationName,
        o.Location,
        om.EnrollmentDate,
        CASE WHEN om.Pending = 1 THEN 'Pending' ELSE 'Active' END AS Status
    FROM OrganizationMembers om
    JOIN Organizations o ON om.OrganizationId = o.OrganizationId
    WHERE om.PeopleId = {}
      AND o.OrganizationStatusId = 30  -- Active orgs only
    ORDER BY om.EnrollmentDate DESC
    """.format(people_id)
    
    return q.QuerySql(sql)

def get_family_members(family_id, exclude_person_id):
    """Get other family members"""
    sql = """
    SELECT 
        p.Name2 AS Name,
        p.Age,
        fp.Description AS Relationship,
        ms.Description AS MemberStatus
    FROM People p
    LEFT JOIN lookup.FamilyPosition fp ON p.PositionInFamilyId = fp.Id
    LEFT JOIN lookup.MemberStatus ms ON p.MemberStatusId = ms.Id
    WHERE p.FamilyId = {}
      AND p.PeopleId != {}
      AND p.IsDeceased = 0
    ORDER BY p.PositionInFamilyId, p.Age DESC
    """.format(family_id, exclude_person_id)
    
    return q.QuerySql(sql)

def get_baptism_hour(people_id):
    """Get baptism hour extra value for a person"""
    if not Config.SHOW_BAPTISM_HOUR:
        return None
    
    # Get the extra value
    baptism_hour = model.ExtraValueText(people_id, Config.BAPTISM_HOUR_EXTRA_VALUE)
    return baptism_hour if baptism_hour else None


def get_engagement_progression(people_id):
    """Get engagement timeline for a person"""
    sql = """
    SELECT 
        'First Attendance' AS Event,
        MIN(MeetingDate) AS EventDate
    FROM Attend
    WHERE PeopleId = {}
      AND AttendanceFlag = 1
    
    UNION ALL
    
    SELECT 
        'Decision Type: ' + dt.Description AS Event,
        p.DecisionDate AS EventDate
    FROM People p
    JOIN lookup.DecisionType dt ON p.DecisionTypeId = dt.Id
    WHERE p.PeopleId = {}
      AND p.DecisionDate IS NOT NULL
    
    UNION ALL
    
    SELECT 
        'New Member Class' AS Event,
        p.NewMemberClassDate AS EventDate
    FROM People p
    WHERE p.PeopleId = {}
      AND p.NewMemberClassDate IS NOT NULL
    
    UNION ALL
    
    SELECT 
        'Baptism' AS Event,
        p.BaptismDate AS EventDate
    FROM People p
    WHERE p.PeopleId = {}
      AND p.BaptismDate IS NOT NULL
    
    UNION ALL
    
    SELECT 
        'Joined: ' + o.OrganizationName AS Event,
        om.EnrollmentDate AS EventDate
    FROM OrganizationMembers om
    JOIN Organizations o ON om.OrganizationId = o.OrganizationId
    WHERE om.PeopleId = {}
      AND o.OrganizationStatusId = 30
    
    ORDER BY EventDate
    """.format(people_id, people_id, people_id, people_id, people_id)
    
    return q.QuerySql(sql)

def generate_html_report(new_members, start_date, end_date):
    html = ""

    # Fallback: if no new members, render a friendly message and return
    if not new_members:
        html += """
        <tr>
            <td style="padding: 0 30px 30px 30px;">
                <p style="margin: 0; color: #4a5568; font-size: 14px;">No people found for the current filter.</p>
            </td>
        </tr>
        """
        return html

    
    
    # Member Cards - Group by families
    # People Section (no standalone header)
    html += """
                        <!-- People Section -->
                        <tr>
                            <td style="padding: 0 30px 30px 30px;">
    """
    
    # Group members by family
    processed_family_ids = set()
    
    for member in new_members:
        # Skip if we've already processed this family
        if member.FamilyId and member.FamilyId in processed_family_ids:
            continue
            
        # Get all family members who are new this week
        family_new_members = []
        if member.FamilyId:
            for m in new_members:
                if m.FamilyId == member.FamilyId:
                    family_new_members.append(m)
            processed_family_ids.add(member.FamilyId)
        else:
            family_new_members = [member]
        
        # If multiple family members, show family card
        if len(family_new_members) > 1:
            html += """
                                <!-- Family Card -->
                                <table border="0" cellpadding="0" cellspacing="0" width="100%" style="background-color: #f8fafc; border: 2px solid #667eea; border-radius: 8px; margin-bottom: 48px;">
                                    <tr>
                                        <td style="padding: 20px;">
                                            <h3 style="margin: 0 0 15px 0; color: #667eea; font-size: 18px; font-weight: 600;">
                                                <span style="background-color: #667eea; color: white; padding: 2px 8px; border-radius: 4px; font-size: 14px; margin-right: 10px;">FAMILY</span>
                                                {} Family
                                            </h3>
            """.format(family_new_members[0].LastName)
            
            # Show each family member
            for fm in family_new_members:
                photo_html = get_member_photo_html(fm)
                html += render_member_info(fm, photo_html, include_family=False)
            
            html += """
                                        </td>
                                    </tr>
                                </table>
            """
        else:
            # Single member card
            member = family_new_members[0]
            photo_html = get_member_photo_html(member)
            
            html += """
                                <!-- Member Card -->
                                <table border="0" cellpadding="0" cellspacing="0" width="100%" style="background-color: #f8fafc; border-radius: 8px; margin-bottom: 64px;">
                                    <tr>
                                        <td style="padding: 20px;">
            """
            
            html += render_member_info(member, photo_html, include_family=True)
            
            html += """
                                        </td>
                                    </tr>
                                </table>
            """
    
    html += """
                            </td>
                        </tr>
                        
                        <!-- Footer -->
                        <tr>
                            <td bgcolor="#f8fafc" style="padding: 30px; text-align: center; border-radius: 0 0 8px 8px;">
                                <p style="margin: 0 0 10px 0; color: #718096; font-size: 14px; font-family: Arial, sans-serif;">
                                    Generated on {} by {} Church Management System
                                </p>
                                <p style="margin: 0; color: #a0aec0; font-size: 12px; font-family: Arial, sans-serif;">
                                    This report contains confidential member information. Please handle with care.
                                </p>
                            </td>
                        </tr>
                    </table>
                </td>
            </tr>
        </table>
    """.format(
        model.DateTime.ToString("MMMM d, yyyy 'at' h:mm tt"),
        model.Setting("NameOfChurch", "TouchPoint")
    )
    
    return html

def get_member_photo_html(member):
    """Generate photo HTML for a member"""
    if Config.INCLUDE_PHOTOS and hasattr(member, 'PhotoUrl') and member.PhotoUrl:
        # Make the photo clickable to view high resolution version
        # Replace MediumUrl with LargeUrl for high res version
        high_res_url = member.PhotoUrl.replace('MediumUrl', 'LargeUrl') if 'MediumUrl' in member.PhotoUrl else member.PhotoUrl
        return '<a href="{}" target="_blank" style="text-decoration: none;"><img src="{}" alt="{}" style="width: 80px; height: 80px; border-radius: 50%; object-fit: cover; cursor: pointer;" title="Click for high resolution"></a>'.format(high_res_url, member.PhotoUrl, member.FullName)
    else:
        # Use initials
        initials = (member.FirstName[:1] if member.FirstName else "") + (member.LastName[:1] if member.LastName else "")
        # Use table-based centering for email compatibility
        return '''<table width="80" height="80" cellpadding="0" cellspacing="0" style="background-color: #667eea; border-radius: 50%;">
            <tr>
                <td align="center" valign="middle" style="color: white; font-size: 28px; font-weight: 600; font-family: Arial, sans-serif;">
                    {}
                </td>
            </tr>
        </table>'''.format(initials)

def render_member_info(member, photo_html, include_family=True):
    """Render member information HTML"""
    html = """
                                            <table border="0" cellpadding="0" cellspacing="0" width="100%">
                                                <tr>
                                                    <td width="100" valign="top">
                                                        {}
                                                    </td>
                                                    <td style="padding-left: 20px;" valign="top">
                                                        <h3 style="margin: 0 0 10px 0; color: #2d3748; font-size: 20px; font-weight: 600;">
                                                            {}
                                                            <a href="/Person2/{}" target="_blank" style="text-decoration: none; margin-left: 10px;" title="View Profile">
                                                                <span style="font-size: 16px; color: #667eea;">&#128100;</span>
                                                            </a>
                                                        </h3>
    """.format(photo_html, member.FullName, member.PeopleId)
    
    # Basic info with email-safe styling
    if member.Age and member.Age > 0:
        age_info = "{} years old".format(member.Age)
        if member.MaritalStatus:
            age_info += ", " + member.MaritalStatus
        html += '<p style="margin: 0 0 5px 0; color: #4a5568; font-size: 14px;">• {}</p>'.format(age_info)
    elif member.MaritalStatus:
        # Show marital status even if no age
        html += '<p style="margin: 0 0 5px 0; color: #4a5568; font-size: 14px;">• {}</p>'.format(member.MaritalStatus)
    
    if member.EmailAddress:
        html += '<p style="margin: 0 0 5px 0; color: #4a5568; font-size: 14px;">• Email: <a href="mailto:{}" style="color: #667eea; text-decoration: none;">{}</a></p>'.format(member.EmailAddress, member.EmailAddress)
    
    if member.CellPhone:
        formatted_phone = model.FmtPhone(member.CellPhone)
        # Create tel: link with just digits
        phone_digits = ''.join(c for c in member.CellPhone if c.isdigit())
        html += '<p style="margin: 0 0 5px 0; color: #4a5568; font-size: 14px;">• Phone: <a href="tel:{}" style="color: #667eea; text-decoration: none;">{}</a></p>'.format(phone_digits, formatted_phone)
    
    if member.PrimaryAddress:
        address = "{}, {} {}".format(
            member.PrimaryAddress,
            member.PrimaryCity or "",
            member.PrimaryZip or ""
        )
        html += '<p style="margin: 0 0 5px 0; color: #4a5568; font-size: 14px;">• Address: {}</p>'.format(address)
    
    # Show qualifying events - Join info and/or Baptism info
    if hasattr(member, 'JoinDateInRange') and hasattr(member, 'BaptismDateInRange'):
        if member.JoinDateInRange and member.JoinDate:
            html += '<p style="margin: 0 0 5px 0; color: #4a5568; font-size: 14px;">• <strong>Joined:</strong> {}</p>'.format(
                member.JoinDate.ToString("MMM d, yyyy")
            )
        
        if member.BaptismDateInRange and member.BaptismDate:
            # Get baptism hour if configured
            baptism_text = '<p style="margin: 0 0 5px 0; color: #4a5568; font-size: 14px;">• <strong>Baptized:</strong> {}'.format(
                member.BaptismDate.ToString("MMM d, yyyy")
            )
            
            if Config.SHOW_BAPTISM_HOUR:
                baptism_hour = get_baptism_hour(member.PeopleId)
                if baptism_hour:
                    baptism_text += ' <span style="color: #667eea; font-weight: 600;">({} Service)</span>'.format(baptism_hour)
            
            baptism_text += '</p>'
            html += baptism_text
    else:
        # Fallback for older logic - show join date
        if member.JoinDate:
            html += '<p style="margin: 0 0 5px 0; color: #4a5568; font-size: 14px;">• Joined: <strong>{}</strong></p>'.format(
                member.JoinDate.ToString("MMM d, yyyy")
            )
    
    # Campus
    if member.Campus:
        html += '<p style="margin: 0 0 5px 0; color: #4a5568; font-size: 14px;">• Campus: {}</p>'.format(member.Campus)
    
    # Show baptism information if not already shown above and they are baptized
    if hasattr(member, 'BaptismDateInRange') and not member.BaptismDateInRange:
        if hasattr(member, 'BaptismDate') and member.BaptismDate and member.BaptismStatusId == 30:  # 30 = Baptized
            baptism_info = '<p style="margin: 0 0 5px 0; color: #4a5568; font-size: 14px;">• Previously Baptized: <strong>{}</strong>'.format(
                member.BaptismDate.ToString("MMM d, yyyy")
            )
            
            # Get baptism hour if configured
            if Config.SHOW_BAPTISM_HOUR:
                baptism_hour = get_baptism_hour(member.PeopleId)
                if baptism_hour:
                    baptism_info += ' <span style="color: #667eea; font-weight: 600;">({} Service)</span>'.format(baptism_hour)
            
            baptism_info += '</p>'
            html += baptism_info
    
    # Family members (only if requested and available)
    if include_family and member.FamilyId:
        family_members = get_family_members(member.FamilyId, member.PeopleId)
        if family_members:
            family_list = ", ".join([fm.Name for fm in family_members])
            html += '<p style="margin: 0 0 10px 0; color: #4a5568; font-size: 14px;">• Family: {}</p>'.format(family_list)
    
    # Badges with inline styles - enhanced to show qualifying events
    badges_html = ""
    
    # Show which events qualified them for this report
    if hasattr(member, 'JoinDateInRange') and hasattr(member, 'BaptismDateInRange'):
        if member.JoinDateInRange and member.BaptismDateInRange:
            badges_html += '<span style="display: inline-block; background-color: #d69e2e; color: #ffffff; padding: 4px 10px; border-radius: 4px; font-size: 12px; font-weight: 600; margin-right: 8px;">New Member & Baptized</span>'
        elif member.JoinDateInRange:
            badges_html += '<span style="display: inline-block; background-color: #c6f6d5; color: #22543d; padding: 4px 10px; border-radius: 4px; font-size: 12px; font-weight: 600; margin-right: 8px;">New Member</span>'
        elif member.BaptismDateInRange:
            badges_html += '<span style="display: inline-block; background-color: #bee3f8; color: #2a4e7c; padding: 4px 10px; border-radius: 4px; font-size: 12px; font-weight: 600; margin-right: 8px;">Recently Baptized</span>'
    else:
        # Fallback for older logic
        if member.DaysSinceJoining <= 30:
            badges_html += '<span style="display: inline-block; background-color: #c6f6d5; color: #22543d; padding: 4px 10px; border-radius: 4px; font-size: 12px; font-weight: 600; margin-right: 8px;">New This Week</span>'
    
    if Config.SHOW_CONNECTION_PATHWAYS and member.Origin and member.Origin != "Not Specified":
        badges_html += '<span style="display: inline-block; background-color: #bee3f8; color: #2a4e7c; padding: 4px 10px; border-radius: 4px; font-size: 12px; font-weight: 600; margin-right: 8px;">{}</span>'.format(member.Origin)
    
    if member.DecisionType:
        badges_html += '<span style="display: inline-block; background-color: #fefcbf; color: #744210; padding: 4px 10px; border-radius: 4px; font-size: 12px; font-weight: 600; margin-right: 8px;">{}</span>'.format(member.DecisionType)
    
    if badges_html:
        html += '<div style="margin-top: 10px;">{}</div>'.format(badges_html)
    
    # Ministry involvements
    involvements = get_member_involvements(member.PeopleId)
    if involvements:
        html += '<div style="margin-top: 15px; padding-top: 15px; border-top: 1px solid #e2e8f0;">'
        html += '<p style="margin: 0 0 8px 0; color: #2d3748; font-size: 14px; font-weight: 600;">Ministry Involvements:</p>'
        for inv in involvements:
            html += '<span style="display: inline-block; background-color: #e2e8f0; color: #4a5568; padding: 4px 12px; border-radius: 15px; font-size: 12px; margin: 0 5px 5px 0;">{}</span>'.format(inv.OrganizationName)
        html += '</div>'
    
    # Engagement progression (if enabled)
    if Config.SHOW_ENGAGEMENT_PROGRESSION:
        progression = get_engagement_progression(member.PeopleId)
        if progression and len(list(progression)) > 0:
            html += '<div style="margin-top: 15px; padding-top: 15px; border-top: 1px solid #e2e8f0;">'
            html += '<p style="margin: 0 0 8px 0; color: #2d3748; font-size: 14px; font-weight: 600;">Engagement Journey:</p>'
            html += '<div style="padding-left: 20px; border-left: 2px solid #667eea;">'
            for i, event in enumerate(progression):
                if event.EventDate:
                    html += '<div style="margin-bottom: 8px; position: relative;">'
                    html += '<div style="position: absolute; left: -26px; top: 2px; width: 10px; height: 10px; background-color: #667eea; border-radius: 50%;"></div>'
                    html += '<span style="color: #718096; font-size: 12px;">{} - </span>'.format(event.EventDate.ToString("MMM d, yyyy"))
                    html += '<span style="color: #4a5568; font-size: 12px;">{}</span>'.format(event.Event)
                    html += '</div>'
            html += '</div></div>'
    
    html += """
                                                    </td>
                                                </tr>
                                            </table>
    """
    
    return html

def send_report_email(html_content, start_date, end_date):
    """Send the report via email"""
    # Format dates for email display
    date_range = q.QuerySqlTop1("""
        SELECT 
            DATENAME(month, CAST('{}' AS datetime)) + ' ' + CAST(DAY(CAST('{}' AS datetime)) AS varchar) AS StartDisplay,
            DATENAME(month, CAST('{}' AS datetime)) + ' ' + CAST(DAY(CAST('{}' AS datetime)) AS varchar) + ', ' + CAST(YEAR(CAST('{}' AS datetime)) AS varchar) AS EndDisplay
    """.format(start_date[:10], start_date[:10], end_date[:10], end_date[:10], end_date[:10]))

    intro_line = "Here's your engagement journey report."

    email_html = """
    <div style="max-width: 900px; margin: 0 auto; font-family: Arial, sans-serif;">
        <p>Hello Team,</p>
        <p>{intro}</p>
        <div style="margin-top: 20px;">
            {report_html}
        </div>
        <p style="margin-top: 30px;">Best regards,<br>{from_name}</p>
    </div>
    """.format(
        intro=intro_line,
        report_html=html_content,
        from_name=Config.EMAIL_FROM_NAME
    )
    
    # Send email using saved query for recipients
    model.Email(
        Config.EMAIL_SAVED_QUERY,      # Saved query name for recipients
        Config.EMAIL_FROM_ID,           # PeopleId of sender
        Config.EMAIL_FROM_ADDRESS,      # From email address
        Config.EMAIL_FROM_NAME,         # From name
        Config.EMAIL_SUBJECT,           # Subject line
        email_html                      # HTML content
    )

# Add controls for running/emailing report
print("""
<div style="margin-bottom: 20px;">
    <!--
    <button onclick="window.location.href='?send_email=true'" class="btn btn-primary">
        Email Report to Staff
    </button>
    -->
    <button onclick="window.print()" class="btn btn-secondary">
        Print Report
    </button>
</div>
""")

# Execute main function
main()