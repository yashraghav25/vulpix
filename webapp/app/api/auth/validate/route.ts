import { NextRequest, NextResponse } from "next/server";

/**
 * Backend API for validating Vulpix user access.
 * This runs on the Vulpix server and should check the internal database.
 */
export async function POST(req: NextRequest) {
  try {
    const { uid, email } = await req.json();

    // 1. TODO: Add your internal database check here
    // Example: const user = await db.collection('vulpix_users').doc(uid).get();
    
    // For now, we simulate a check. 
    // You can replace this logic with a check against a specific domain or whitelist.
    const isAuthorized = true; // Replace with: !!user.exists;

    if (!isAuthorized) {
      return NextResponse.json(
        { authorized: false, message: "User not found in Vulpix database." },
        { status: 403 }
      );
    }

    return NextResponse.json({ authorized: true });
  } catch (error) {
    return NextResponse.json(
      { authorized: false, message: "Internal server error during validation." },
      { status: 500 }
    );
  }
}
