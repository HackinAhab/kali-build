#!/usr/bin/env python3
# Description: Download a binary from Github releases.
# Known Issues:
# - Github ratelimit is 60 requests per hour for unauthenticated requests. Need to do better arg parsing, so we can grab multiple files off the same release. For example linpeas/winpeas makes two requests to grab metadata, when it could just make one.
# - Improve unarchiving releases. For example chainsaw has a zip with chainsaw/*. I put the location to /opt/ so it doesn't create /opt/chainsaw/chainsaw. Zip extract should handle this logic.
# Author: Ippsec
# Version: 1.0

import requests
import sys
import io
import os
import re
import tarfile, gzip, zipfile
import shutil
import stat
from pathlib import Path, PurePosixPath

def get_github_latest(repo):
    """
    Get the latest release metadata from Github, returns json.
    """
    url = f"https://api.github.com/repos/{repo}/releases/latest"
    response = requests.get(url, timeout=(10, 120))
    response.raise_for_status()
    return response.json()

def get_github_release_url(metadata, regex):
    """
    Get the url for the release file that matches the regex.
    Returns: URL of the Binary
    """
    try:
        regex = re.compile(regex)    
        for item in metadata["assets"]:
            if re.findall(regex, item["name"]):        
                return item["browser_download_url"]
        raise Exception("No matching file found")
    except Exception as e:
        raise Exception(e)

def get_http_binary_file(url):
    """
    Get the binary file from the url. 
    Returns: the binary file in a BytesIO Object.
    """
    response = requests.get(url, timeout=(10, 120))
    response.raise_for_status()
    return io.BytesIO(response.content)

def safe_output_path(directory, name):
    """Reject archive traversal and existing symlinks before writing as root."""
    relative = PurePosixPath(name)
    if relative.is_absolute() or ".." in relative.parts or "\\" in name or ":" in name:
        raise ValueError(f"Unsafe archive path: {name}")
    base = Path(directory).resolve()
    target = base.joinpath(*relative.parts)
    if not target.resolve().is_relative_to(base):
        raise ValueError(f"Unsafe archive path outside destination: {name}")
    current = target
    while current != base:
        if current.is_symlink():
            raise ValueError(f"Unsafe archive symlink: {name}")
        current = current.parent
    return target


def extract_gz(compressed_data, output_directory, name=None):
    """
    Extract the gzip file.
    Returns: Nothing
    """
    try:
        if not name:
            raise ValueError("An explicit output filename is required for gzip assets")
        target = safe_output_path(output_directory, name)
        target.parent.mkdir(parents=True, exist_ok=True)
        with gzip.GzipFile(fileobj=compressed_data, mode="rb") as gz:
            with target.open("wb") as f_out:
                shutil.copyfileobj(gz, f_out)
        target.chmod(0o755)
    except Exception as e:
        raise Exception(e)

def extract_tar(compressed_data, out_file):
    """
    Extract the tar file from the gzip file.
    Returns: Nothing
    """
    try:
        with tarfile.open(fileobj=compressed_data, mode="r:gz") as tar:
            members = tar.getmembers()
            for member in members:
                safe_output_path(out_file, member.name)
                if not (member.isfile() or member.isdir()):
                    raise ValueError(f"Unsafe archive link or special file: {member.name}")
            for member in members:
                target = safe_output_path(out_file, member.name)
                if member.isdir():
                    target.mkdir(parents=True, exist_ok=True)
                else:
                    target.parent.mkdir(parents=True, exist_ok=True)
                    source = tar.extractfile(member)
                    if source is None:
                        raise ValueError(f"Missing archive file data: {member.name}")
                    with source, target.open("wb") as dest:
                        shutil.copyfileobj(source, dest)
                    target.chmod(0o755 if member.mode & 0o111 else 0o644)
    except Exception as e:
        raise Exception(e)

def extract_zip(compressed_data, out_file):
    """
    Extract the zip file.
    Returns: Nothing
    """
    try:
        with zipfile.ZipFile(compressed_data, 'r') as zip_ref:
            for member in zip_ref.infolist():
                safe_output_path(out_file, member.filename)
                mode = member.external_attr >> 16
                if stat.S_ISLNK(mode):
                    raise ValueError(f"Unsafe archive link: {member.filename}")
            for member in zip_ref.infolist():
                target = safe_output_path(out_file, member.filename)
                if member.is_dir():
                    target.mkdir(parents=True, exist_ok=True)
                else:
                    target.parent.mkdir(parents=True, exist_ok=True)
                    with zip_ref.open(member) as source, target.open("wb") as dest:
                        shutil.copyfileobj(source, dest)
                    target.chmod(0o755 if (member.external_attr >> 16) & 0o111 else 0o644)
    except Exception as e:
        raise Exception(e)
    
    

def get_github_release(repo, regex, output_directory, name=None):
    """
    Get the latest release from Github and download the file that matches the regex.
    Returns: Nothing
    """
    try:
        verify_directory_exists(output_directory)
        metadata = get_github_latest(repo)
        url = get_github_release_url(metadata, regex)
        f_bytes = get_http_binary_file(url)
        
        if url.endswith(".tar.gz"):
            extract_tar(f_bytes, output_directory)
        elif url.endswith(".gz"):
            extract_gz(f_bytes, output_directory, name or url.split("/")[-1][:-3])
        elif url.endswith(".zip"):
            extract_zip(f_bytes, output_directory)
        else:
            if not name:
                # If no name is provided, use the name from the url.
                name = url.split("/")[-1]
            target = safe_output_path(output_directory, name)
            with target.open("wb") as f_out:
                f_out.write(f_bytes.read())   
            target.chmod(0o755)
    except Exception as e:
        raise Exception(e)

def verify_directory_exists(directory):
    """
    Verify that the directory exists, if not create it.
    Returns: Nothing
    """
    try:
        if not os.path.exists(directory):
            os.makedirs(directory)
    except Exception as e:
        raise Exception(e)

if __name__ == "__main__":
    # get number of args
    if len(sys.argv) >= 4:
        repo = sys.argv[1]
        regex = sys.argv[2]
        output_directory = sys.argv[3]
        name = ''
    
        if len(sys.argv) == 5:
            name = sys.argv[4]

        try:            
            get_github_release(repo, regex, output_directory, name)
            sys.exit(0)
        except Exception as e:
            print(e)

    print("Usage: python gitdownload.py <repo> <regex> <output_directory> <name:optional>")    
    print("Example: python gitdownload.py jpillora/chisel _darwin_amd64.gz /tmp chisel_darwin_amd64")
    sys.exit(1)

