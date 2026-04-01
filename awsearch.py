import argparse
import sys
import os
import concurrent.futures
from core.wordlists import MaskEngine
from core.aws import AWSContext
from modules import get_enumerator

def parse_var_arg(arg: str) -> tuple[str, list[str]]:
    """
    Dynamically handles user injection on the command line.
    Supported formats: [string, list, file_path]
    """
    if "=" not in arg:
        print(f"[!] Invalid argument in --var: '{arg}'. Use key=value.")
        sys.exit(1)
        
    key, val = arg.split("=", 1)
    
    if os.path.isfile(val):
        with open(val, "r", encoding="utf-8") as f:
            words = [line.strip() for line in f if line.strip()]
        return key, words
    
    if "," in val:
        words = [w.strip() for w in val.split(",") if w.strip()]
        return key, words
    
    return key, [val]

def read_lines(filepath: str) -> list[str]:
    """Reads lines from a file and returns a list of strings."""
    with open(filepath, "r", encoding="utf-8") as f:
        return [line.strip() for line in f if line.strip()]

def handle_modular_help():
    """Intercepts traditional help if the user requests help for a specific module."""
    if "-h" not in sys.argv and "--help" not in sys.argv:
        return
        
    if "--service" not in sys.argv and "-s" not in sys.argv:
        return

    try:
        idx = sys.argv.index("--service") if "--service" in sys.argv else sys.argv.index("-s")
        svc_target = sys.argv[idx + 1].lower()
        
        if svc_target == "s3":
            print("AwSearch - S3 Module")
            print("  --deep-scan        Activates N-endpoint S3 validation (global hosted-style and regional) bypassing native DNS limitations.")
            sys.exit(0)
            
        elif svc_target == "lambda":
            print("\nAwSearch - Lambda Module ")
            print("  --lam-mode         [stealth|active] Lambda Invocation Strategy (Default: stealth)")
            print("                       * stealth: Tries Invoke(DryRun) only. Zero Management noise.")
            print("                       * active : Tries GetFunction API. Alerts account but can dump metadata/env vars.")
            sys.exit(0)
    except (ValueError, IndexError):
        pass 

def setup_arg_parser():
    """Configures and returns the CLI argument parser."""
    parser = argparse.ArgumentParser(
        description="AwSearch - Cloud Asset BruteForce via Mask-Engine",
        usage="awsearch.py [options] [service] [service_options]",
        formatter_class=argparse.RawTextHelpFormatter
    )
    
    # Mask Flags
    parser.add_argument("--masks", "-m", help="Permutation generation mask or unique fixed string (e.g., '{target}-{service}-{env}')")
    parser.add_argument("--var", "-v", action="append", default=[], help="Default values to populate the mask (e.g., --var target=path/to/file --var env=dev,hml)")
    
    # Lazy Mode Flags
    parser.add_argument("--target", help="Generic permutation value. The system will use common service names and prefixed masks.")
    parser.add_argument("--service", "-s", nargs="+", help="Target service enumeration module:\n   * s3\n   * lambda", default=["s3"])

    # AWS Auth and OPSEC Flags
    parser.add_argument("--profile", help="Profile name defined in ~/.aws/credentials")
    parser.add_argument("--access-key", help="AWS Access Key ID")
    parser.add_argument("--secret-key", help="AWS Secret Access Key")
    parser.add_argument("--session-token", help="AWS Session Token")
    parser.add_argument("--region", help="Target enumeration region (default: us-east-1)", default="us-east-1")
    parser.add_argument("--threads", "-t", type=int, default=3, help="Number of simultaneous threads (Default: 3)")
    parser.add_argument("--delay-min", type=int, default=0, help="Minimum wait time between requests (ms) (e.g., 500)")
    parser.add_argument("--delay-max", type=int, default=0, help="Maximum wait time between requests (ms) (e.g., 1500)")
    parser.add_argument("--deep-scan", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--lam-mode", choices=["stealth", "active"], default="stealth", help=argparse.SUPPRESS)

    # Operation Flags
    parser.add_argument("--preview", nargs="?", const="all", default=False, help="Generates a wordlist with permutations without attacking. Prints to shell or saves to file (e.g., --preview out.txt)")

    return parser.parse_args()

def initialize_engine(args):
    """Initializes the MaskEngine based on provided variables and masks."""
    variables = {}
    for var_str in args.var:
        k, values = parse_var_arg(var_str)
        variables[k] = values

    masks = []
    if args.masks:
        if os.path.isfile(args.masks):
            masks = read_lines(args.masks)
        else:
            masks = [m.strip() for m in args.masks.split(',')]  
    else:
        if not args.target:
            print("[!] MaskEngine initialization failed - Use '--masks' or '--target' to generate a list.")
            sys.exit(1)
            
        masks = ["{target}-{service}-{env}"]
        if "target" not in variables:
            variables["target"] = read_lines(args.target) if os.path.isfile(args.target) else [args.target]
        if "service" not in variables:
            variables["service"] = args.service
        if "env" not in variables:
            variables["env"] = ["dev", "prod", "hml", "stg", "api", "bkp", "test", "v1", "v2", "uat"]

    return MaskEngine(masks=masks, variables=variables)

def handle_preview(engine, args):
    """Executes preview mode if the --preview flag is provided."""
    if not args.preview:
        return
        
    print(f"[*] Engine Preview (Permutation Visualization):")
    try:
        if args.preview == "all":
            for word in engine.generate():
                print(word)
        else:
            filepath = args.preview
            with open(filepath, "w", encoding="utf-8") as f:
                for word in engine.generate():
                    f.write(f"{word}\n")
            print(f"[*] Preview saved successfully to: {filepath}")
    except ValueError as e:
        print(str(e))
        sys.exit(1)
    
    sys.exit(0)

def validate_auth_args(args):
    """Ensures the user provided an AWS authentication method."""
    if not args.profile and not (args.access_key and args.secret_key):
        print("\n[!] An authentication method is required.")
        print("Use flag '--profile [name]' or key pair '--access-key / --secret-key'")
        sys.exit(1)

def setup_aws_context(args):
    """Configures the AWS communication middleware."""
    try:
        aws_ctx = AWSContext(
            profile_name=args.profile,
            akia=args.access_key,
            secret=args.secret_key,
            token=args.session_token,
            region=args.region,
            delay_min=args.delay_min,
            delay_max=args.delay_max,
            deep_scan=args.deep_scan,
            lam_mode=args.lam_mode
        )

        print("[*] SDK Configured successfully")

        if args.delay_min or args.delay_max:
            print(f"[*] Jitter enabled ({args.delay_min} - {args.delay_max} ms)")
        return aws_ctx
    except Exception as e:
        print(str(e))
        sys.exit(1)

def load_active_modules(args, aws_ctx):
    """Loads and validates permissions for each requested service."""
    active_enumerators = []
    
    for svc in args.service:
        try:
            enum_instance = get_enumerator(svc, aws_ctx)
            enum_instance.validate_permissions()
            print(f"[*] Module {svc.upper()} loaded successfully")
            active_enumerators.append((svc, enum_instance))
        except RuntimeError as e:
            print(f"[!] Ignoring module {svc.upper()} - {str(e)}")
        except ValueError as e:
            print(str(e))
            sys.exit(1)
            
    if not active_enumerators:
        print("\n[!] No modules were loaded successfully.")
        sys.exit(1)
            
    names = [s for s, _ in active_enumerators]
    print(f"[*] Active Modules ({len(active_enumerators)}): {', '.join(names)}")  
    return active_enumerators

def execute_scan(engine, active_enumerators, threads):
    """Manages parallel execution of enumeration threads."""
    def worker_enum(w: str):
        res = []
        for svc_name, enumerator in active_enumerators:
            res.append((svc_name, enumerator.enumerate(w)))
        return w, res

    print(f"[*] Starting scan [{threads} Threads]")
    
    try:
        count = 0
        word_gen = engine.generate()
        
        with concurrent.futures.ThreadPoolExecutor(max_workers=threads) as executor:
            active_futures = set()
            
            while True:
                while len(active_futures) < (threads * 2):
                    try:
                        next_word = next(word_gen)
                        active_futures.add(executor.submit(worker_enum, next_word))
                    except StopIteration:
                        break
                        
                if not active_futures:
                    break
                    
                done, active_futures = concurrent.futures.wait(
                    active_futures, return_when=concurrent.futures.FIRST_COMPLETED
                )
                
                for future in done:
                    count += 1
                    try:
                        w, results = future.result()
                        for svc_name, result in results:
                            if "Not Found" not in result['status'] and "Inexistente" not in result['status']:
                                sys.stdout.write("\r" + " " * 50 + "\r")
                                print(f"[+] ({svc_name.upper()}) {result['target']}")
                    except Exception:
                        pass
                        
        print(f"\n[*] Reconnaissance finished. Total tested permutations: {count}")

    except KeyboardInterrupt:
        print(f"\n\n[!] Execution interrupted (Ctrl-C).")
        sys.exit(0)

def main():
    """Main entry point orcherstrating the tool flow."""
    handle_modular_help()
    args = setup_arg_parser()

    engine = initialize_engine(args)
    handle_preview(engine, args)
    
    validate_auth_args(args)
    aws_ctx = setup_aws_context(args)
    
    active_enumerators = load_active_modules(args, aws_ctx)
    execute_scan(engine, active_enumerators, args.threads)

if __name__ == "__main__":
    main()
