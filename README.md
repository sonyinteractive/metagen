# MetaGen
![ScreenShot](Screenshots/v03_Index_Viewer.png?raw=true "MetaGen Index Viewer UI")

[![Python Version](https://img.shields.io/badge/python-3.12-4B8BBE?style=flat-square)](https://www.python.org/downloads/release/python-3121/)

<p align="center"><em>A Filesystem Indexing Tool Designed to Support the Preservation of Projects</em></p>

# What is 'MetaGen'?
MetaGen is a tool written in Python with a GUI in PySide that scans file directories, collects metadata about every file it finds, and compiles that information into a large .csv file called an "Index". It uses open libraries like Mutagen and packaged binaries like the various PlayStation platform SDKs to collect unique file metadata that would be tedious to collect otherwise.

# Setup
### Downloading a Compiled Release
<span style="color:red;">**Note**</span>: Compiled releases are few and far between to ensure stability. If you want the latest changes, it is recommend to follow the development workflow outlined in **Setting up a Development Environment**.

1. Go to the 'Releases' page of the repository
2. Select the Latest release
3. Download the .zip file and unzip it locally
4. Follow the steps in the **Downloading Prerequisite Tools** section
4. Run the `metagen.exe` file. 

### 1B - Setting up the Development Environment
1. Download the required version of Python (See the version badge at the top of this README for the exact version)

2. Clone the MetaGen repository by running:
    ```
    git clone <https_url>
    ```

3. Follow the steps in the **Downloading Prerequisite Tools** section

4. Open a Terminal and CD into the `metagen` folder

5. Run the following to get the required Python libraries:
    ```
    pip install -r requirements.txt
    ```

    It is recommended to use a Virtual Environment (venv) to isolate the MetaGen dependencies from your system installation, but this is merely a suggestion.

### Downloading Prequisite Tools
MetaGen's 'Extensions' system relies on third-party binaries to process and interpret file types. However, due to their potential size, they are not kept within MetaGen's source code, and must be downloaded separately to allow those plugins to function.

Please refer to the **Extensions** section for what tools need to be downloaded for each Extension, and the installation instructions for them.

<span style="color:red;">**Note**</span>: This only applies to local development workflows. Compiled releases of MetaGen come with the third-party binaries for ease of use.


# Getting Started - Using the Interface
### Opening MetaGen
1. Either Click on the `metagen.exe` if using a compiled release, or by running the following if you have a development environment set up
    ```
    python metagen.py
    ```

### Creating a New Project
1. Go to **File->New Project**
2. Choose a location and project name, and click 'Ok'

### Generating an Index
1. Fill out the fields in the **Configuration** tab
![ScreenShot](Screenshots/v03_Configuration_Settings.png?raw=true "MetaGen Configuration Details")
2. Go to **Index->Generate Index**. 

    <span style="color:red;">**Note**</span>: Depending on the amount of data to process, this may take a long, long time. Please monitor the Output window. When the processing is complete, you should see something like the following:

    ![ScreenShot](Screenshots/v03_Generate_Index_Output.png?raw=true "MetaGen Configuration Details")

### View a Generated Index
Indexes are simple .csv files which can be opened in a variety of methods. A simple way of previewing an index file is using MetaGen's built-in viewer. Keep in mind this will only load a small portion of the file.
1. Go to **Index->Load Index**

# Getting Started -  Using the CLI
<span style="color:red;">**Note**</span>: Not all features are available through the CLI as it was designed with the sole function of generating indexes. If you want access to the full suite of features, please follow the steps in the **Using the U.I** section.

1. To access the help text of the CLI: 
    ```
    python metagen.py --help
    ```
    ![ScreenShot](Screenshots/v03_CLI_Help_Text.png?raw=true "MetaGen CLI Help Text")

2. To generate an index: 
    ```
    python metagen.py --use_cli -p <absolute_metagen_project_path>
    ```
    ![ScreenShot](Screenshots/v03_CLI_Output.png?raw=true "MetaGen CLI Output")

# Extensions - The 'Plugin' System
![ScreenShot](Screenshots/v1_ExtensionExample.png?raw=true "Example of a MetaGen Extensions")
MetaGen's core purpose is to serve as an orchestrator for file processing and analysis. To support this and future growth, a plugin-like system called the 'Extensions' feature was added.

Extensions define what file formats they support, and the unique processing logic that is ran to extract metadata from those formats. They also support executing third-party tools which need to be downloaded separately in order for MetaGen to function correctly.

Please refer to the following table for all native Extensions and their respective download instructions

### Extensions List
| Name | Tool Download Link | Instructions
| -------- | -------- | -------- |
| AudioVisual | https://www.gyan.dev/ffmpeg/builds/  | 1. Download the latest 'Full' build zip <br> 2. Extract the .zip contents add it to the `Extensions/AudioVisual/Tools` folder under the folder name `FFMPEG`<br><br>Alternatively, if you have have 'ffprobe' in PATH, it will be used instead.
| Image | https://exiftool.org/  | 1. Download the latest zip based on your OS <br> 2. Extract the .zip contents, excluding the version-specific folder and add it to the `Extensions/Image/Tools` folder under the folder name `ExifTool`
| Document | https://exiftool.org/  | 1. Download the latest zip based on your OS <br> 2. Extract the .zip contents, excluding the version-specific folder and add it to the `Extensions/Documents/Tools` folder under the folder name `ExifTool`
| Game Builds | Requires Specialized Platform Creator Accounts  | Since this extension uses tools gated by privileged access, I can not provide instructions. If you have legal access to the SDK tools for the supported platforms, either contact me or review the code for the corresponding invocations. 
