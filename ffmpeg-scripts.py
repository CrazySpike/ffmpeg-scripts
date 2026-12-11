#!/usr/bin/python

import argparse
import os
import subprocess

from pathlib import Path

base_gpu_cmd = [
    "ffmpeg",
    "-hwaccel", "vaapi",
    "-hwaccel_output_format", "vaapi",
    "-vaapi_device", "/dev/dri/renderD128",
    "-i", "{file}",
]
base_cpu_cmd = [
    "ffmpeg",
    "-vaapi_device", "/dev/dri/renderD128",
    "-i", "{file}",
]

base_gpu_params = [
    "-map", "0:v:0",
    "-map", "0:a?",
    "-map", "0:s?",
    "-c:v", "{codec}_vaapi",
    "-qp", "20",
    "-c:a", "copy",
    "-c:s", "copy",
    "-max_interleave_delta", "0",
    "-avoid_negative_ts", "make_zero",
    "-fflags", "+genpts",
    "{file}",
]
base_cpu_params = [
    "-map", "0:v:0",
    "-map", "0:a?",
    "-map", "0:s?",
    "-vf", "format=nv12,hwupload",
    "-c:v", "{codec}_vaapi",
    "-qp", "20",
    "-c:a", "copy",
    "-c:s", "copy",
    "-max_interleave_delta", "0",
    "-avoid_negative_ts", "make_zero",
    "-fflags", "+genpts",
    "{file}",
]

base_concatenate = [
    "ffmpeg",
    "-f", "concat",
    "-safe", "0",
    "-i", "mylist.txt",
    "-map", "0",
    "-c", "copy",
    "{file}",
]

def get_file(input):
    output = []

    for entry in input:
        if os.path.isdir(entry):
            for path in Path(entry).rglob("*"):
                if not os.path.isdir(path):
                    if str(path).lower().endswith((".mkv", ".mp4")):
                        output.append(os.path.abspath(path))
        else:
            if entry.lower().endswith((".mkv", ".mp4")):
                output.append(os.path.abspath(entry))

    return output

def ffmpeg_comp(use_cpu, input, codec, delete):
    cmd = ""
    file_list = get_file(input)

    for file in file_list:
        input_file = Path(file).resolve()
        output_file = input_file.with_name(f"{input_file.stem}_tmp{input_file.suffix}")
        if use_cpu:
            cmd = [arg.format(file=input_file) for arg in base_cpu_cmd] + [arg.format(codec=codec, file=output_file) for arg in base_cpu_params]
        else:
            cmd = [arg.format(file=input_file) for arg in base_gpu_cmd] + [arg.format(codec=codec, file=output_file) for arg in base_gpu_params]

        try:
            subprocess.run(cmd, text=True, check=True)
        except subprocess.CalledProcessError as e:
            print(f"FFmpeg failed with exit code {e.returncode}")
            raise

        if delete:
            try:
                output_file.replace(input_file)
            except OSError as e:
                print(f"Deleting file failed with exit code {e}")
                raise

    print("\nFinished compressing!\n")

def ffmpeg_cut(use_cpu, input, start, end, codec, delete):
    cmd = ""
    file_list = get_file(input)

    time = ""
    if end == 0:
        time = ["-ss", str(start),]
    else:
        time = ["-ss", str(start), "-to", str(end),]

    for file in file_list:
        input_file = Path(file)
        output_file = input_file.with_name(f"{input_file.stem}_tmp{input_file.suffix}")
        if use_cpu:
            cmd = [arg.format(file=input_file) for arg in base_cpu_cmd] + time + [arg.format(codec=codec, file=output_file) for arg in base_cpu_params]
        else:
            cmd = [arg.format(file=input_file) for arg in base_gpu_cmd] + time + [arg.format(codec=codec, file=output_file) for arg in base_gpu_params]

        try:
            subprocess.run(cmd, text=True, check=True)
        except subprocess.CalledProcessError as e:
            print(f"FFmpeg failed with exit code {e.returncode}")
            raise

        if delete:
            try:
                output_file.replace(input_file)
            except OSError as e:
                print(f"Deleting file failed with exit code {e}")
                raise

    print("\nFinished cutting!\n")

def ffmpeg_concat(input, concat, delete):
    file_list = get_file(input)

    cmd = [arg.format(file=concat[0]) for arg in base_concatenate]

    concat_file = open("mylist.txt", "w")
    for file in file_list:
        concat_file.write(f"file {file}\n")
    concat_file.close()

    try:
        subprocess.run(cmd, text=True, check=True)
    except subprocess.CalledProcessError as e:
        print(f"FFmpeg failed with exit code {e.returncode}")
        raise

    if delete:
        try:
            os.remove("mylist.txt")
        except OSError as e:
            print(f"Deleting mylist.txt failed with exit code {e}")
            raise

    print("\nFinished concatenating!\n")

def pos_time(value):
    time = float(value)
    if time <= 0:
        raise argparse.ArgumentTypeError("time must be above or equal to 0s")
    return time

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="ffmpeg-scripts is a python program that can compress,\
                                    cut, and concatenate video files")

    parser.add_argument("--comp", "-cm", type=str, choices=["hevc", "h264"], help="Compress video files")
    parser.add_argument("--cut", "-ct", action="store_true", help="Cut video files from and to specified time")
    parser.add_argument("-ss", type=pos_time, default=0, help="Cut video files from this time")
    parser.add_argument("-to", type=pos_time, default=0, help="Cut video files to this time")
    parser.add_argument("--concat", "-cc", type=str, nargs=1, help="Concatenate two or more video files together")
    parser.add_argument("-cpu", action="store_true", help="Use CPU instead of GPU")
    parser.add_argument("--delete", "-del", action="store_true", help="Delete original or supporting files after operation")
    parser.add_argument("--input", "-i", type=str, nargs="*", help="Input directories/files")
    
    args = parser.parse_args()

    if not args.comp and not args.cut and not args.concat:
        parser.error("command requires a script to run; use -h for more information")

    if (args.ss or args.to) and not args.cut:
        parser.error("-ss and -to requires --cut or -ct; use -h for more information")

    if args.concat and len(args.input) < 2:
        parser.error("--concat or -ct requires more than one file input; use -h for more information")

    if not args.input:
        parser.error("command requires --input or -i; use -h for more information")

    if args.comp and not args.cut:
        ffmpeg_comp(args.cpu, args.input, args.comp, args.delete)
    elif args.cut:
        if args.comp and (args.ss or args.to):
            ffmpeg_cut(args.cpu, args.input, args.ss, args.to, args.comp, args.delete)
        else:
            parser.error("--cut or -ct requires --comp or -cm and -ss or -to; use -h for more information")
    elif args.concat:
        if not args.comp and not args.cut:
            ffmpeg_concat(args.input, args.concat, args.delete)
        else:
            parser.error("--concat or -cc requires requires only --input or -i; use -h for more information")
