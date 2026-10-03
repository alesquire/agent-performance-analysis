// pcprobe: minimal gRPC client of product-catalog for the benchmark harness (not instrumented).
//
//	pcprobe wait <addr> <timeout_s>          retry ListProducts until it succeeds; prints ms until success
//	pcprobe call <addr> <method> [arg]       one call: list | get <id> | search <query>; prints the item count
package main

import (
	"context"
	"fmt"
	"os"
	"strconv"
	"time"

	pb "github.com/opentelemetry/opentelemetry-demo/src/product-catalog/genproto/oteldemo"
	"google.golang.org/grpc"
	"google.golang.org/grpc/credentials/insecure"
)

func main() {
	if len(os.Args) < 3 {
		fmt.Fprintln(os.Stderr, "usage: pcprobe wait <addr> <timeout_s> | call <addr> <list|get|search> [arg]")
		os.Exit(2)
	}
	conn, err := grpc.NewClient(os.Args[2], grpc.WithTransportCredentials(insecure.NewCredentials()))
	if err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(1)
	}
	defer conn.Close()
	c := pb.NewProductCatalogServiceClient(conn)

	switch os.Args[1] {
	case "wait":
		timeout, _ := strconv.Atoi(os.Args[3])
		start := time.Now()
		// A fresh connection per attempt: a refused connection puts a gRPC channel into reconnect backoff (1 s),
		// which would add up to a second to the measured startup.
		for time.Since(start) < time.Duration(timeout)*time.Second {
			cc, _ := grpc.NewClient(os.Args[2], grpc.WithTransportCredentials(insecure.NewCredentials()))
			ctx, cancel := context.WithTimeout(context.Background(), 500*time.Millisecond)
			_, err := pb.NewProductCatalogServiceClient(cc).ListProducts(ctx, &pb.Empty{})
			cancel()
			cc.Close()
			if err == nil {
				fmt.Println(time.Since(start).Milliseconds())
				return
			}
			time.Sleep(10 * time.Millisecond)
		}
		fmt.Fprintln(os.Stderr, "timeout")
		os.Exit(1)
	case "call":
		ctx, cancel := context.WithTimeout(context.Background(), 5*time.Second)
		defer cancel()
		arg := ""
		if len(os.Args) > 4 {
			arg = os.Args[4]
		}
		var n int
		switch os.Args[3] {
		case "list":
			r, e := c.ListProducts(ctx, &pb.Empty{})
			err, n = e, len(r.GetProducts())
		case "get":
			r, e := c.GetProduct(ctx, &pb.GetProductRequest{Id: arg})
			err = e
			if r != nil {
				n = 1
			}
		case "search":
			r, e := c.SearchProducts(ctx, &pb.SearchProductsRequest{Query: arg})
			err, n = e, len(r.GetResults())
		}
		if err != nil {
			fmt.Fprintln(os.Stderr, err)
			os.Exit(1)
		}
		fmt.Println(n)
	}
}
