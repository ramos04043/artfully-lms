"""
Authentication Dependencies
"""
from fastapi import Depends, HTTPException, status, Header
from typing import Optional
import httpx
import logging

from app.core.config import settings
from app.zendbx_client import db

logger = logging.getLogger(__name__)


async def get_current_user_from_zendbx(authorization: Optional[str] = Header(None)) -> dict:
    """
    Get current user from custom JWT token
    
    This validates our custom JWT token and retrieves the corresponding app_users record.
    
    Flow:
    1. Extract Bearer token from Authorization header
    2. Decode and validate JWT token
    3. Extract user_id from token payload
    4. Query app_users table using id
    5. Return app_users record
    """
    if not authorization:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    # Extract token from "Bearer <token>"
    try:
        scheme, token = authorization.split()
        if scheme.lower() != "bearer":
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid authentication scheme",
                headers={"WWW-Authenticate": "Bearer"},
            )
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authorization header",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    # Decode and validate JWT token
    try:
        from jose import JWTError, jwt
        from datetime import datetime
        
        # Decode token
        payload = jwt.decode(
            token,
            settings.SECRET_KEY,
            algorithms=[settings.ALGORITHM]
        )
        
        # Extract user_id from token
        user_id: str = payload.get("sub")
        if user_id is None:
            logger.warning("Token missing 'sub' claim")
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid token payload",
                headers={"WWW-Authenticate": "Bearer"},
            )
        
        # Check token expiration
        exp = payload.get("exp")
        if exp:
            exp_datetime = datetime.fromtimestamp(exp)
            if datetime.now() > exp_datetime:
                logger.warning(f"Token expired for user {user_id}")
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Token expired",
                    headers={"WWW-Authenticate": "Bearer"},
                )
        
        logger.info(f"Token validated for user_id: {user_id}")
        
    except JWTError as e:
        logger.warning(f"JWT decode error: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
            headers={"WWW-Authenticate": "Bearer"},
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Unexpected error during token validation: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token validation failed",
        )
    
    # Query app_users table using user_id
    try:
        # Only query columns that definitely exist: id, email, username, password_hash
        app_users = await db.select(
            "app_users",
            columns="id,email,username",
            filters={"id": user_id}
        )
        
        if not app_users or len(app_users) == 0:
            logger.warning(f"No app_users record found for user_id: {user_id}")
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="User not registered in application",
            )
        
        user = app_users[0]
        
        # Extract first_name and last_name from username (format: FirstName_LastName)
        username = user.get('username', user['email'].split('@')[0])
        name_parts = username.split('_') if '_' in username else [username, '']
        user['first_name'] = name_parts[0] if name_parts else 'User'
        user['last_name'] = name_parts[1] if len(name_parts) > 1 else ''
        
        # Determine role from email (admin@artfully.in = ADMIN, others = STAFF)
        user['role'] = 'ADMIN' if 'admin' in user['email'].lower() else 'STAFF'
        
        # Set defaults for fields that don't exist in table
        user['is_active'] = True
        user['phone'] = ''
        user['auth_user_id'] = None
        
        logger.info(f"Authenticated user: {user['email']} (role: {user['role']})")
        return user
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error querying app_users: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve user information",
        )


async def require_admin(user: dict = Depends(get_current_user_from_zendbx)) -> dict:
    """
    Require user to be ADMIN
    """
    if user.get("role") != "ADMIN":
        logger.warning(f"Access denied: User {user.get('email')} attempted admin access with role {user.get('role')}")
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin access required",
        )
    return user


async def require_staff(user: dict = Depends(get_current_user_from_zendbx)) -> dict:
    """
    Require user to be STAFF (or ADMIN)
    """
    role = user.get("role")
    if role not in ["STAFF", "ADMIN"]:
        logger.warning(f"Access denied: User {user.get('email')} attempted staff access with role {role}")
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Staff access required",
        )
    return user
