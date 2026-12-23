"
I am the tests that the tests of the runner run: one for each way in which a test can end. I say that I am abstract, so that no tool runs me by itself.

```smalltalk
(DsSample selector: #testFailure) run
```
"
Class {
	#name : 'DsSample',
	#superclass : 'TestCase',
	#classVars : [
		'Shared'
	],
	#category : 'Downstream-Tests',
	#package : 'Downstream-Tests'
}

{ #category : 'testing' }
DsSample class >> isAbstract [
	"Only the tests of the runner may run me."

	^ true
]

{ #category : 'tests' }
DsSample >> expectedFailures [

	^ #( #testKnownFailure #testRepairedFailure )
]

{ #category : 'tests' }
DsSample >> oldMessage [

	self deprecated: 'Send nothing instead.'
]

{ #category : 'tests' }
DsSample >> testDeprecated [

	self oldMessage.
	self assert: 1 equals: 1
]

{ #category : 'tests' }
DsSample >> testError [

	self error: 'wrong'
]

{ #category : 'tests' }
DsSample >> testFailure [

	self assert: 1 equals: 2
]

{ #category : 'tests' }
DsSample >> testForkedError [
	"The error comes in another process, and SUnit reports it when the test ends."

	[ self error: 'in a fork' ] forkAt: Processor activePriority + 1.
	self assert: 1 equals: 1
]

{ #category : 'tests' }
DsSample >> testHalt [

	Halt signal
]

{ #category : 'tests' }
DsSample >> testKnownFailure [

	self fail
]

{ #category : 'tests' }
DsSample >> testPass [

	self assert: 1 equals: 1
]

{ #category : 'tests' }
DsSample >> testRepairedFailure [

	self assert: 1 equals: 1
]

{ #category : 'tests' }
DsSample >> testSkip [

	self skip
]

{ #category : 'tests' }
DsSample >> testSlow [

	self timeLimit: 200 milliSeconds.
	(Delay forSeconds: 5) wait
]
